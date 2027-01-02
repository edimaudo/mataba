const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {setTimeout: wait} = require('node:timers/promises');
class Element {
    constructor(tag) { this.tag=tag; this.children=[]; this.listeners={}; this.style={}; this.textContent=''; this.value=''; this.hidden=false; }
    append(...children) { this.children.push(...children); }
    replaceChildren(...children) { this.children=children; }
    setAttribute(k,v) { this[k]=v; }
    addEventListener(k,f) { this.listeners[k]=f; }
    click() { if (!this.disabled) this.listeners.click?.(); }
}
const names=['province-select','legal-domain-select','directory-results','directory-count','directory-context','directory-search-label','directory-more','directory-update','directory-search','directory-more-status'];
const elems=Object.fromEntries(names.map(k=>[k,new Element(k)]));
elems['province-select'].value='ON';elems['legal-domain-select'].value='employment';
const events={}, storage=new Map(), requests=[];
const profile=(i)=>({name:'Fixture '+i,firm:'Test Firm',city:'Toronto',profile_url:'https://example.org/'+i,legal_domain:'employment'});
const result=(province,ids,more,checked)=>({province_code:province,legal_domain:'employment',language:'en',legal_domain_name:'Employment Law',lawyers:ids.map(profile),checked_ids:checked,has_more:more,status:more?'partial':'ok'});
const context={
    document:{getElementById:id=>elems[id],createElement:tag=>new Element(tag),addEventListener:(k,f)=>events[k]=f},
    window:{matabaLanguage:'en',matabaAllTranslations:{en:{provinces:{ON:'Ontario',BC:'British Columbia'},legal_domains:{employment:'Employment Law'}}}},
    sessionStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},
    URL,URLSearchParams,AbortController,setTimeout,clearTimeout,Date,console,
    fetch:async (url,opts)=>{
        requests.push([url,opts]);
        if (opts.method==='POST') {
            assert.deepEqual(JSON.parse(opts.body).checked_ids,['a'.repeat(32)]);
            await wait(40);
            return {ok:true,json:async()=>result('ON',[2,3],false,['b'.repeat(32)])};
        }
        const province=new URL(url,'https://mataba.test').searchParams.get('province');
        return {ok:true,json:async()=>result(province,province==='ON'?[1,2]:[4],province==='ON',['a'.repeat(32)])};
    }
};
(async()=>{
    vm.runInNewContext(fs.readFileSync('.test-output/directory.js','utf8'),context);
    events.DOMContentLoaded(); await wait(100);
    const cards=()=>elems['directory-results'].children.filter(x=>x.tag==='article');
    assert.equal(cards().length,2);
    assert.equal(elems['directory-more'].hidden,false);
    elems['directory-more'].click();
    assert.equal(cards().length,2);
    assert.equal(elems['directory-more'].disabled,true);
    await wait(100);
    assert.equal(cards().length,3);
    assert.equal(elems['directory-more'].hidden,true);
    assert.match(elems['directory-more-status'].textContent,/1 additional profile/);
    elems['province-select'].value='BC'; events['mataba:provincechange'](); await wait(100);
    assert.equal(cards().length,1);
    elems['province-select'].value='ON';events['mataba:provincechange']();await wait(100);
    assert.equal(cards().length,3);
    assert.equal(requests.length,3);
    console.log('Directory JavaScript DOM simulation passed: continuation, append, deduplication, exhaustion, and identical-query cache reuse.');
})().catch(e=>{console.error(e);process.exitCode=1});
