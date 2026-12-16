// Judgments: [{query, split:'development'|'test', relevance:{episode_id:0|1|2}}].
// Pooled judgments are not exhaustive recall ground truth.
import fs from 'node:fs/promises';
import {pipeline,env} from '@huggingface/transformers';
import {bm25,cosine,searchable} from '../src/search.mjs';
import {MODEL,OPTIONS,POOLING} from '../src/embedding-config.mjs';
const path=process.argv[2];if(!path)throw Error('Usage: node scripts/evaluate-search.mjs ../artifacts/search-judgments.json');
const queries=JSON.parse(await fs.readFile(path));
const manifest=JSON.parse(await fs.readFile('public/data/manifest.json'));
const embeddings=JSON.parse(await fs.readFile('public/data/embeddings.json'));
if(embeddings.model!==MODEL||embeddings.options.revision!==OPTIONS.revision)throw Error('Embedding model mismatch');
const test=queries.filter(q=>q.split==='test');if(!test.length)throw Error('No held-out human judgments');
env.cacheDir='../data/model-cache';const extractor=await pipeline('feature-extraction',MODEL,OPTIONS);
const records=[];
for(const q of test){
 if(Object.values(q.relevance).some(v=>![0,1,2].includes(v)))throw Error('Relevance grades must be 0, 1, or 2');
 const v=Array.from((await extractor(q.query,POOLING)).data);
 const methods={bm25:bm25(q.query,manifest.episodes.map(searchable)),semantic:manifest.episodes.map(e=>cosine(v,embeddings.vectors.find(x=>x.id===e.id).vector))};
 for(const [method,scores] of Object.entries(methods)){
 const ids=manifest.episodes.map((e,i)=>({id:e.id,score:scores[i]})).sort((a,b)=>b.score-a.score).slice(0,5).map(x=>x.id);
 if(ids.some(id=>!(id in q.relevance)))throw Error(`Judge all top-five results for query: ${q.query}`);
 const grades=ids.map(id=>q.relevance[id]);const dcg=a=>a.reduce((s,g,i)=>s+(2**g-1)/Math.log2(i+2),0);
 const ideal=dcg(Object.values(q.relevance).sort((a,b)=>b-a).slice(0,5));
 records.push({query:q.query,method,ndcg5:ideal?dcg(grades)/ideal:0,hit5:Number(grades.some(g=>g>0)),ids});
 }
}
const summary=Object.fromEntries(['bm25','semantic'].map(m=>{const a=records.filter(r=>r.method===m);return[m,{n:a.length,ndcg5:a.reduce((s,r)=>s+r.ndcg5,0)/a.length,hit5:a.reduce((s,r)=>s+r.hit5,0)/a.length}]}));
await fs.writeFile('../artifacts/search-evaluation.json',JSON.stringify({summary,records,note:'Human-judged pooled relevance; no exhaustive recall claim.'},null,2));console.log(summary);
