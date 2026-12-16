import test from 'node:test';import assert from 'node:assert/strict';import {bm25,cosine,searchable} from '../src/search.mjs';
test('BM25 ranks relevant documents and handles empty corpus',()=>{const r=bm25('drawer',['open the drawer','pick up a cup']);assert.ok(r[0]>r[1]);assert.deepEqual(bm25('x',[]),[])});
test('search inputs exclude labels and human review',()=>{assert.equal(searchable({task:'pick cup',label:'failure',source_label:'failure'}),'pick cup ')});
test('cosine handles zero vectors',()=>{assert.equal(cosine([0,0],[1,2]),0);assert.ok(Math.abs(cosine([1,2],[1,2])-1)<1e-9)});
