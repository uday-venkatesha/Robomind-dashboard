import fs from 'node:fs/promises';
import {pipeline,env} from '@huggingface/transformers';
import {MODEL,OPTIONS,POOLING} from '../src/embedding-config.mjs';
import {searchable} from '../src/search.mjs';
env.cacheDir='../data/model-cache';
const manifest=JSON.parse(await fs.readFile('public/data/manifest.json','utf8'));
const extractor=await pipeline('feature-extraction',MODEL,OPTIONS);
const vectors=[];
for(const ep of manifest.episodes){const out=await extractor(searchable(ep),POOLING);vectors.push({id:ep.id,vector:Array.from(out.data)});}
await fs.writeFile('public/data/embeddings.json',JSON.stringify({model:MODEL,options:OPTIONS,documents:manifest.episodes.map(e=>({id:e.id,text:searchable(e)})),vectors}));
console.log(`Embedded ${vectors.length} episodes`);
