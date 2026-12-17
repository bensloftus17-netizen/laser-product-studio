const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const test = require('node:test');
const vm = require('node:vm');

test('coverage separates live, unavailable, curated and last saved checks', async () => {
 const listeners = new Map();
 const els = new Map();
 const el = id => {
  if (!els.has(id)) els.set(id, {value:id==='launchStatusFilter'?'all':'', textContent:'', innerHTML:'',
   querySelectorAll(){return []}, classList:{remove(){},add(){}},
   addEventListener(type, fn){listeners.set(id+':'+type,fn)}});
  return els.get(id);
 };
 const row = {id:'Wera:1',brand:'Wera',title:'Kraftform',model:'1',variants:[
  {title:'Kraftform kit 1',url:'https://www.wera.de/en/tools/kit1'},
  {title:'Kraftform kit 2',url:'https://www.wera.de/en/tools/kit2'}]};
 const saved = {brand:'GEDORE',status:'saved',listing_count:2,checked_at:'2026-12-10T09:00:00Z',
  source:'https://www.gedore.com/en-de/'};
 const curated = {brand:'Knipex',status:'curated',listing_count:1};
 el('launchSnapshot').textContent = JSON.stringify({results:[row],sources:[saved,curated],warnings:[]});
 let fail = false;
 const report = {results:[row],live_ids:[row.id],live_brands:['Wera'],warnings:[],sources:[
  {...saved,scan_failed:true},curated,{brand:'Wera',status:'live',listing_count:1,
    checked_at:'2026-12-10T13:00:00Z',source:'https://www.wera.de/en/tools/new-products-innovations'},
  {brand:'Milwaukee',status:'unavailable',listing_count:0,scan_failed:true}]};
 vm.runInNewContext(readFileSync('static/launch_watch.js','utf-8'),{document:{getElementById:el},
  localStorage:{getItem:()=>null,setItem(){}},fetch:async()=>{if(fail)throw Error('timeout');return {ok:true,json:async()=>report};}});
 assert.match(el('launchCoverage').innerHTML,/Saved listings/);
 assert.match(el('launchCoverage').innerHTML,/Curated only/);
 assert.match(el('launchDetail').innerHTML,/View 2 official variants/);
 await listeners.get('launchScan:click')();
 assert.match(el('launchCoverageSummary').textContent,/1 of 3 sources checked live/);
 assert.match(el('launchCoverage').innerHTML,/Saved listings · live check failed/);
 assert.match(el('launchCoverage').innerHTML,/Unavailable/);
 fail = true;
 await listeners.get('launchScan:click')();
 assert.doesNotMatch(el('launchCoverage').innerHTML,/Checked live/);
 assert.match(el('launchResults').innerHTML,/Kraftform/);
});
