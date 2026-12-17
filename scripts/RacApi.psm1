# Requires PowerShell 7.4 or newer. No third-party modules.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Write-RacJson {
    param($Value, [string]$Path)
    ConvertTo-Json -InputObject $Value -Depth 100 | Set-Content -LiteralPath $Path -Encoding utf8
}

function Get-RacJson {
    param([string]$Path)
    $text=Get-Content -LiteralPath $Path -Raw -Encoding utf8
    if ($PSVersionTable.PSVersion -ge [version]'7.5') { return (ConvertFrom-Json -InputObject $text -AsHashtable -Depth 100 -DateKind String) }
    return (ConvertFrom-Json -InputObject $text -AsHashtable -Depth 100)
}

function Get-RacCount {
    param($Value, [string]$Field)
    if (($Value -isnot [long] -and $Value -isnot [int]) -or $Value -lt 0) {
        throw "Invalid non-negative integer: $Field"
    }
    return [long]$Value
}

function Invoke-RacJson {
    param([System.Net.Http.HttpClient]$Client, [string]$Url, [string]$Destination,
          [string]$Log, $Config)
    $uri = [uri]$Url
    if ($uri.Scheme -cne 'https' -or $uri.Host -cne 'api.rockarch.org') { throw 'Unexpected API host.' }
    for ($attempt=1; $attempt -le $Config.max_attempts; $attempt++) {
        Start-Sleep -Seconds $Config.request_delay_seconds
        $started = [DateTimeOffset]::UtcNow.ToString('o')
        $response = $null; $status = $null; $message = $null; $retry = $false; $retryAfter = $null
        try {
            $response = $Client.GetAsync($uri).GetAwaiter().GetResult()
            $status = [int]$response.StatusCode
            if ($null -ne $response.Headers.RetryAfter) {
                $ra = $response.Headers.RetryAfter
                if ($null -ne $ra.Delta) { $retryAfter = [math]::Max(0,[math]::Ceiling($ra.Delta.TotalSeconds)) }
                elseif ($null -ne $ra.Date) { $retryAfter = [math]::Max(0,[math]::Ceiling(($ra.Date - [DateTimeOffset]::UtcNow).TotalSeconds)) }
            }
            if ($status -eq 200) {
                $bytes = $response.Content.ReadAsByteArrayAsync().GetAwaiter().GetResult()
                [IO.File]::WriteAllBytes($Destination, $bytes)
            } else {
                $message = "HTTP $status"
                $retry = $status -in @(408,429,500,502,503,504)
            }
        } catch {
            $message = $_.Exception.Message
            # Only retry transport failures, not local file/permission failures.
            $e = $_.Exception
            while ($null -ne $e.InnerException) { $e = $e.InnerException }
            $retry = ($e -is [System.Net.Http.HttpRequestException] -or $e -is [System.Net.Sockets.SocketException] -or $e -is [OperationCanceledException] -or $e -is [TimeoutException] -or ($e -is [System.IO.IOException] -and $null -eq $response))
        } finally {
            if ($null -ne $response) { $response.Dispose() }
            $entry = [ordered]@{url=$Url; attempt=$attempt; started_utc=$started; finished_utc=[DateTimeOffset]::UtcNow.ToString('o'); http_status=$status; retry_after_seconds=$retryAfter; error=$message}
            if ($status -eq 200 -and $null -eq $message -and (Test-Path -LiteralPath $Destination)) {
                $entry['sha256'] = (Get-FileHash -LiteralPath $Destination -Algorithm SHA256).Hash.ToLowerInvariant()
            }
            ConvertTo-Json -InputObject $entry -Compress | Add-Content -LiteralPath $Log -Encoding utf8
        }
        if ($status -eq 200 -and $null -eq $message) { return (Get-RacJson $Destination) }
        if (-not $retry -or $attempt -eq $Config.max_attempts) { throw "Request failed: $Url ($message)" }
        $wait = [math]::Max(10 * [math]::Pow(2,($attempt-1)), [double]$retryAfter)
        if ($wait -gt $Config.max_retry_wait_seconds) { throw "Retry-After exceeds configured limit; stopping: $Url" }
        Write-Warning "Temporary failure ($message). Waiting $wait seconds before retry."
        Start-Sleep -Seconds ([int][math]::Ceiling($wait))
    }
}

function Measure-RacFacets {
    param($Data)
    $online = Get-RacCount $Data.online.doc_count 'online.doc_count'
    $formats = [System.Collections.Generic.Dictionary[string,long]]::new([StringComparer]::Ordinal)
    if ($Data.format -isnot [array]) { throw 'format must be an array' }
    foreach ($b in $Data.format) {
        if ($b.key -isnot [string] -or [string]::IsNullOrWhiteSpace($b.key) -or $formats.ContainsKey($b.key)) { throw 'Invalid/duplicate format key' }
        $formats.Add($b.key, (Get-RacCount $b.doc_count 'format.doc_count'))
    }
    $sum = [long]0
    foreach ($v in $formats.Values) { $sum += $v }
    # Preserve the returned creator/subject buckets; they are not exhaustive.
    $result=[ordered]@{online_records=$online; format=$formats; format_assignments=$sum; min_date=$Data.min_date.value; max_date=$Data.max_date.value}
    foreach ($field in @('creator','subject')) {
        $buckets=[System.Collections.Generic.List[object]]::new()
        if ($Data.Contains($field)) {
            if ($Data[$field] -isnot [array]) { throw "Invalid facet array: $field" }
            foreach ($b in $Data[$field]) {
                if ($b.key -isnot [string]) { throw "Invalid facet key: $field" }
                $buckets.Add([ordered]@{key=$b.key;doc_count=(Get-RacCount $b.doc_count "$field.doc_count")})
            }
        }
        $result[$field]=$buckets.ToArray()
    }
    return $result
}

function Measure-RacCollection {
    param($Data, [string]$Id, [string]$Name)
    $total = Get-RacCount $Data.total 'total'
    $totalHits = Get-RacCount $Data.total_hits 'total_hits'
    if ($Data.hits -isnot [array]) { throw "hits must be an array: $Id" }
    if ($total -ne $totalHits -or $totalHits -ne $Data.hits.Count) { throw "Minimap counts disagree: $Id" }
    $seen = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    $objects=0; $collections=0; $onlineObjects=0; $onlineCollections=0
    foreach ($h in $Data.hits) {
        if ($h.uri -isnot [string] -or $h.uri -cnotmatch '^/(objects|collections)/[A-Za-z0-9]+$') { throw "Unexpected URI in $Id" }
        if (-not $seen.Add($h.uri)) { throw "Duplicate URI in ${Id}: $($h.uri)" }
        if ($h.online -isnot [bool]) { throw "Unknown online status in ${Id}: $($h.uri)" }
        if ($h.title -isnot [string]) { throw "Unexpected title in $Id" }
        if ($h.uri.StartsWith('/objects/', [StringComparison]::Ordinal)) {
            $objects++; if ($h.online) { $onlineObjects++ }
        } else {
            $collections++; if ($h.online) { $onlineCollections++ }
        }
    }
    $quote = $null
    if ($objects -gt 0) { $quote = 100.0 * $onlineObjects / $objects }
    return [ordered]@{id=$Id; name=$Name; total=$total; total_hits=$totalHits; objects=$objects; collections=$collections; online_objects=$onlineObjects; offline_objects=$objects-$onlineObjects; online_collections=$onlineCollections; online_descendants=$onlineObjects+$onlineCollections; online_quote_percent=$quote; consistency_passed=$true}
}

function Compare-RacCollection {
    param($Previous, $Current, [string]$CollectionId)
    $old = [System.Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
    $new = [System.Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
    foreach ($h in $Previous.hits) { $old.Add($h.uri,$h) }
    foreach ($h in $Current.hits) { $new.Add($h.uri,$h) }
    foreach ($uri in $new.Keys) {
        if (-not $old.ContainsKey($uri)) {
            [ordered]@{collection_id=$CollectionId; uri=$uri; event='NEW_IN_SCOPE'; old=$null; new=$new[$uri]}
            continue
        }
        $a=$old[$uri]; $b=$new[$uri]
        if ($a.online -ne $b.online) {
            $event=if ($b.online) {'BECAME_ONLINE'} else {'NO_LONGER_ONLINE'}
            [ordered]@{collection_id=$CollectionId; uri=$uri; event=$event; old=$a; new=$b}
        }
        if ($a.title -cne $b.title) {
            [ordered]@{collection_id=$CollectionId; uri=$uri; event='TITLE_CHANGED'; old=$a; new=$b}
        }
    }
    foreach ($uri in $old.Keys) {
        if (-not $new.ContainsKey($uri)) {
            [ordered]@{collection_id=$CollectionId; uri=$uri; event='MISSING_FROM_SCOPE'; old=$old[$uri]; new=$null}
        }
    }
}
Export-ModuleMember -Function Write-RacJson,Get-RacJson,Invoke-RacJson,Measure-RacFacets,Measure-RacCollection,Compare-RacCollection
