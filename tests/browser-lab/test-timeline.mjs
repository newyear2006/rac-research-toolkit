import {test} from 'node:test';
import assert from 'node:assert/strict';
import {timelineBins,drillBins,panAnchor,eventWindow,validDay} from '../../browser-lab/timeline.mjs';
test('24 contiguous decade bins with the initial historical window',()=>{const bins=timelineBins('1920-01-01','decade');assert.equal(bins.length,24);assert.deepEqual(bins[0],{from:'1800-01-01',to:'1809-12-31'});assert.equal(bins.at(-1).to,'2039-12-31');assert.equal(panAnchor('1920-01-01','decade',1),'2160-01-01');});
test('month/day bins preserve leap days and year boundaries',()=>{const bins=timelineBins('2000-02-20','month');assert.ok(bins.some(b=>b.from==='2000-02-01'&&b.to==='2000-02-29'));assert.ok(timelineBins('2000-02-29','day').some(b=>b.from==='2000-02-29'&&b.to===b.from));assert.deepEqual(eventWindow('2000-03-01',1,1),{from:'2000-02-29',to:'2000-03-02'});});
test('valid bounds, invalid calendar days and edge navigation',()=>{assert.equal(validDay('1900-02-29'),false);assert.equal(validDay('0000-01-01'),false);assert.throws(()=>eventWindow('1963-11-22',-1,7));assert.throws(()=>timelineBins('1963-11-22','hour'));for(const scale of ['decade','year','month','day']){const low=timelineBins('0001-01-01',scale),high=timelineBins('9999-12-31',scale);assert.equal(low[0].from,'0001-01-01');assert.equal(high.at(-1).to,'9999-12-31');assert.ok([...low,...high].every(b=>validDay(b.from)&&validDay(b.to)&&b.from<=b.to));}assert.deepEqual(eventWindow('0001-01-01',7,0),{from:'0001-01-01',to:'0001-01-01'});});

test('drill shows exactly the calendar children, leap days and clipped calendar limits',()=>{
 const years=drillBins({from:'1960-01-01',to:'1969-12-31'},'year');assert.equal(years.length,10);assert.deepEqual(years[3],{from:'1963-01-01',to:'1963-12-31'});
 const months=drillBins(years[3],'month');assert.equal(months.length,12);assert.deepEqual(months[10],{from:'1963-11-01',to:'1963-11-30'});
 assert.equal(drillBins(months[10],'day').length,30);assert.equal(drillBins({from:'2000-02-01',to:'2000-02-29'},'day').length,29);assert.equal(drillBins({from:'1900-02-01',to:'1900-02-28'},'day').length,28);
 assert.equal(drillBins({from:'0001-01-01',to:'0009-12-31'},'year').length,9);assert.equal(drillBins({from:'9990-01-01',to:'9999-12-31'},'year').length,10);assert.equal(drillBins({from:'9999-12-01',to:'9999-12-31'},'day').length,31);
 assert.throws(()=>drillBins({from:'1963-01-02',to:'1963-12-31'},'month'),/parent period/);
});
