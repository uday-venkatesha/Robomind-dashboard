import { pipeline, env } from '@huggingface/transformers';
// @ts-ignore Shared with offline embedding build.
import { MODEL, OPTIONS, POOLING } from './embedding-config.mjs';
env.allowLocalModels=false;
let extractor: any;
self.onmessage=async({data})=>{try{extractor ||= await pipeline('feature-extraction',MODEL,OPTIONS); const out=await extractor(data.query,POOLING);self.postMessage({id:data.id,vector:Array.from(out.data)});}catch(e){self.postMessage({id:data.id,error:String(e)});}};
