#Requires -Version 7.4
BeforeAll {
    $ErrorActionPreference='Stop'
    Import-Module RacResearchToolkit -ErrorAction Stop
    $script:info=Connect-RacCatalogue -Path $env:RAC_TEST_DB -ProviderPath $env:RAC_TEST_PROVIDER
    $script:known=Search-RacCatalogue -FindingAid FA057 -Box 13 -Folder 197
    $script:parent=$known | Get-RacCatalogueAncestor -Immediate
    $script:resource=Get-RacFindingAid FA057
}
AfterAll { Disconnect-RacCatalogue }
Describe 'Local PowerShell Archive Explorer on the immutable catalogue' {
    It 'retrieves both archival components and resources by ID or full pipeline object' {
        $known.aspace_uri | Should -BeExactly '/repositories/2/archival_objects/66306'
        (Get-RacCatalogueNode -Id $known.id).component_id | Should -BeExactly $known.component_id
        ($resource | Get-RacCatalogueNode).kind | Should -BeExactly 'resource'
        ($known | Get-RacCatalogueNode).online_status | Should -BeExactly 'not_verified'
    }
    It 'returns root-to-parent ancestors and the immediate parent' {
        $parents=@($known | Get-RacCatalogueAncestor)
        $parents.Count | Should -BeGreaterThan 1
        $parents[0].id | Should -Be $resource.id
        $parents[-1].id | Should -Be $known.parent_id
        $parent.id | Should -Be $known.parent_id
        for($i=1;$i -lt $parents.Count;$i++){ $parents[$i].parent_id | Should -Be $parents[$i-1].id }
        @($resource | Get-RacCatalogueAncestor).Count | Should -Be 0
    }
    It 'lists direct children rather than all descendants' {
        $children=@($parent | Get-RacCatalogueChild -Limit 1000)
        $children.Count | Should -BeGreaterThan 1
        $children.id | Should -Contain $known.id
        @($children | Where-Object parent_id -ne $parent.id).Count | Should -Be 0
        @($known | Get-RacCatalogueChild).Count | Should -Be 0
    }
    It 'supports stable cursor pagination and unbounded direct-child counts' {
        $first=@($parent | Get-RacCatalogueChild -Limit 1)
        $second=@($parent | Get-RacCatalogueChild -AfterId $first[0].id -Limit 1)
        $second[0].id | Should -BeGreaterThan $first[0].id
        $total=($parent | Get-RacCatalogueChild -CountOnly).child_count
        ($parent | Get-RacCatalogueChild -AfterId $first[0].id -CountOnly).child_count | Should -Be ($total-1)
    }
    It 'filters direct children and retains pipeline objects for METS lookup' {
        $children=@($parent | Get-RacCatalogueChild -Level file -Limit 1000)
        $children.id | Should -Contain $known.id
        @($children | Where-Object level -ne 'file').Count | Should -Be 0
        $d=@($children | Where-Object id -eq $known.id | Get-RacDigitalObject)
        $d.digital_id | Should -Contain '88e6a63b-c9b9-4165-94d3-d89c7e95bb40'
    }
    It 'rejects stale pipeline identities and nonexistent IDs' {
        $bad=$known | Select-Object *
        $bad.source_url='https://example.invalid/ead/FA057.xml'
        { $bad | Get-RacCatalogueChild } | Should -Throw
        $bad=$known | Select-Object *; $bad.component_id='changed'
        { $bad | Get-RacCatalogueNode } | Should -Throw
        { Get-RacCatalogueNode -Id 999999999 } | Should -Throw
    }
    It 'exports a deduplicated local list and rehydrates native objects in original order' {
        $path=Join-Path $TestDrive 'roundtrip.json'
        $saved=@($known,$parent,$known) | Export-RacResearchSelection -Path $path -Label 'Research test'
        $saved.Count | Should -Be 2
        $raw=Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
        $raw.source_commit | Should -BeExactly $info.SourceCommit
        $raw.database_sha256 | Should -BeExactly '9cb902b64b99642937a8a045ef7a4ede6ce36f427add8a036c69f1660fdf5954'
        $items=@(Import-RacResearchSelection $path)
        $items.Count | Should -Be 2
        $items[0].id | Should -Be $known.id
        $items[1].id | Should -Be $parent.id
        $items[0].access_notes | Should -BeExactly $known.access_notes
        @($items[0] | Get-RacDigitalObject).Count | Should -BeGreaterThan 0
    }
    It 'does not create directories or files with WhatIf' {
        $dir=Join-Path $TestDrive 'not-created'
        $known | Export-RacResearchSelection -Path (Join-Path $dir 'selection.json') -WhatIf
        (Test-Path -LiteralPath $dir) | Should -BeFalse
    }
    It 'never overwrites a research list' {
        $path=Join-Path $TestDrive 'existing.json'; 'original' | Set-Content -LiteralPath $path
        { $known | Export-RacResearchSelection -Path $path } | Should -Throw
        (Get-Content -LiteralPath $path) | Should -BeExactly 'original'
    }
    It 'rejects research-list export into a Git working tree' {
        $dir=Join-Path $TestDrive 'git-test'; $null=New-Item -ItemType Directory -Path (Join-Path $dir '.git') -Force
        $path=Join-Path $dir 'sub/selection.json'
        { $known | Export-RacResearchSelection -Path $path } | Should -Throw
        (Test-Path -LiteralPath $path) | Should -BeFalse
    }
    It 'rejects mismatched snapshot, database hash and node identity before yielding results' {
        $path=Join-Path $TestDrive 'original.json'; $null=@($known,$parent) | Export-RacResearchSelection -Path $path
        $original=Get-Content -LiteralPath $path -Raw
        $badPath=Join-Path $TestDrive 'bad.json'
        $doc=$original | ConvertFrom-Json; $doc.source_commit='0'*40
        $doc | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $badPath
        { Import-RacResearchSelection $badPath } | Should -Throw
        $doc=$original | ConvertFrom-Json; $doc.database_sha256='0'*64
        $doc | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $badPath
        { Import-RacResearchSelection $badPath } | Should -Throw
        $doc=$original | ConvertFrom-Json; $doc.entries[1].blob='0'*40
        $doc | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $badPath
        $seen=[Collections.Generic.List[object]]::new()
        { Import-RacResearchSelection $badPath | ForEach-Object { $seen.Add($_) } } | Should -Throw
        $seen.Count | Should -Be 0
    }
    It 'requires a connected catalogue for navigation' {
        Disconnect-RacCatalogue
        try { { Get-RacCatalogueNode -Id 1 } | Should -Throw }
        finally { $null=Connect-RacCatalogue -Path $env:RAC_TEST_DB -ProviderPath $env:RAC_TEST_PROVIDER }
    }
}
