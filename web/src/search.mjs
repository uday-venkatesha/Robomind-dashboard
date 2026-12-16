export const tokens = s => s.toLowerCase().match(/[a-z0-9]+/g) || [];
export function bm25(query, documents) {
 const docs=documents.map(tokens), q=tokens(query), avg=docs.reduce((a,d)=>a+d.length,0)/(docs.length||1);
 return docs.map(d=>q.reduce((s,w)=>{const f=d.filter(t=>t===w).length,df=docs.filter(a=>a.includes(w)).length;return s+Math.log(1+(docs.length-df+.5)/(df+.5))*f*2.2/(f+1.2*(.25+.75*d.length/(avg||1))||1)},0));
}
export function cosine(a,b){return a.reduce((s,v,i)=>s+v*b[i],0)/(Math.hypot(...a)*Math.hypot(...b)||1)}
export const searchable=e=>[e.task,e.analysis?.summary||'',...(e.analysis?.evidence||[]).map(x=>x.observation)].join(' ');
