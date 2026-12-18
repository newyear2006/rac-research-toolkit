#Requires -Version 7.4
BeforeAll {
    $ErrorActionPreference = 'Stop'
    Import-Module RacResearchToolkit -ErrorAction Stop
    $script:info = Connect-RacCatalogue -Path $env:RAC_TEST_DB -ProviderPath $env:RAC_TEST_PROVIDER
}
AfterAll { Disconnect-RacCatalogue }
Describe 'Published catalogue / native module' {
    It 'opens the exact expected source and schema' {
        $info.SourceCommit | Should -BeExactly '70e53b6748e7b206585fa25be6c5be265ff9cb5d'
        $info.Schema | Should -BeExactly '1'
        $info.ReadOnly | Should -BeTrue
        $info.Status | Should -BeExactly 'complete_with_documented_repairs'
    }
    It 'does not allow writes even via the private SQL function' {
        InModuleScope RacResearchToolkit { { Invoke-RacSql 'CREATE TABLE rac_write_probe(x)' } | Should -Throw }
    }
    It 'reports the published counts' {
        $stats = Get-RacCatalogueStatistics
        $stats.node_rows | Should -Be 683644
        $stats.components | Should -Be 682394
        $stats.file_item | Should -Be 654702
        $stats.resources | Should -Be 1250
        $stats.mets | Should -Be 23106
        $stats.mets_exact | Should -Be 23083
        $stats.distinct_linked_components | Should -Be 22809
        $stats.repaired_resources | Should -Be 2
    }
    It 'resolves a known signature with provenance, METS and access context' {
        $rows = @(Search-RacCatalogue -FindingAid FA057 -Box 13 -Folder 197)
        $rows.Count | Should -Be 1
        $r = $rows[0]
        $r.aspace_uri | Should -BeExactly '/repositories/2/archival_objects/66306'
        $r.mets_evidence | Should -BeExactly 'exact_export_link'
        $r.online_status | Should -BeExactly 'not_verified'
        $r.access_notes | Should -Match 'restricted'
        @($r.effective_containers | Where-Object type -eq 'box')[0].value | Should -Be '13'
        $r.ancestor_context.Count | Should -BeGreaterThan 0
        $r.digital_objects.Count | Should -BeGreaterThan 0
        ($r.raw_fields.dates[0].attributes.normal) | Should -BeExactly '1909/1914'
    }
    It 'returns the same archival row through pipeline and identifiers' {
        $r = Search-RacCatalogue -FindingAid FA057 -Box 13 -Folder 197
        ($r | Get-RacArchivalObject).id | Should -Be $r.id
        (Get-RacArchivalObject -FindingAid FA057 -ComponentId $r.component_id).id | Should -Be $r.id
        (Get-RacArchivalObject -AspaceUri $r.aspace_uri).id | Should -Contain $r.id
        @($r | Get-RacDigitalObject).Count | Should -Be $r.digital_objects.Count
    }
    It 'reads the resource separately' {
        $r = Get-RacFindingAid FA057
        $r.kind | Should -BeExactly 'resource'
        $r.aid | Should -BeExactly 'FA057.xml'
    }
    It 'does not treat SQL syntax or FTS operators as executable input' {
        @(Search-RacCatalogue -FindingAid "FA057' OR 1=1 --").Count | Should -Be 0
        @(Search-RacCatalogue '" OR *' -FindingAid FA057 -Limit 5).Count | Should -BeLessOrEqual 5
        { Search-RacCatalogue '***' } | Should -Throw
        { Search-RacCatalogue } | Should -Throw
        { Search-RacCatalogue -YearFrom 1948 -YearTo 1947 } | Should -Throw
    }
    It 'preserves JSON values and Unicode token boundaries' {
        InModuleScope RacResearchToolkit {
            $v = ConvertFrom-RacJson '{"empty":[],"single":[1],"date":"1947-11-01T00:00:00Z","n":null}'
            $v.empty.Count | Should -Be 0
            $v.single.Count | Should -Be 1
            $v.single[0] | Should -Be 1
            $v.date | Should -BeExactly '1947-11-01T00:00:00Z'
            $null -eq $v.n | Should -BeTrue
            @(Get-RacWords 'Müller_OR 1947').Count | Should -Be 3
        }
    }
    It 'can close and reopen without reloading provider assemblies' {
        Disconnect-RacCatalogue
        { Get-RacCatalogueInfo } | Should -Throw
        $new = Connect-RacCatalogue -Path $env:RAC_TEST_DB -ProviderPath $env:RAC_TEST_PROVIDER
        $new.SourceCommit | Should -BeExactly $info.SourceCommit
    }
}
