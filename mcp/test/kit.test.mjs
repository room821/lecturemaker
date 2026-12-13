import {test} from 'node:test';
import assert from 'node:assert/strict';
import {searchMaterials,materialDetail} from '../src/index.js';
import {assemble} from '../../lecture-sim/scripts/assemble-experiment.mjs';
test('search and restrictions',()=>{
 const catalog={cdn_base:'root',materials:[{id:'science-kit',keywords:['실험','큐벳'],approx_ko:'가상',unsupported_parts_ko:['x']},{id:'bio',keywords:['문']}]};
 assert.deepEqual(searchMaterials(catalog,'아동문학교육'),[]);
 assert.equal(searchMaterials(catalog,'큐벳 실험')[0].id,'science-kit');
 assert.equal(materialDetail(catalog,'science-kit').approx_ko,'가상');
 assert.deepEqual(materialDetail(catalog,'science-kit').unsupported_parts_ko,['x']);
});
test('typed series and guards',()=>{
 const api={kit:{models:[{id:'a',inputs:[{key:'x',unit:'m',value:1}],output:{key:'y',unit:'m'}}]},run:(_,s)=>({value:s.x*2})};
 assert.equal(assemble(api,{steps:[{id:'a'}],vary:'x'}).sample(3).y,6);
 assert.throws(()=>assemble(api,{steps:[{id:'a'},{id:'a',from:'y'}],vary:'x'}));
});
