function predict(text,model){
  const input=Array.from(text.toLowerCase().replaceAll('？','?').replace(/[\s.,!，。]+/g,'').replace(/\d+/g,'0'))
  const ids=[2,...input.slice(0,54).map(c=>vocab[c]??1),3]
  while(ids.length<56)ids.push(0)
  const emb=ids.map(i=>model['emb.weight'][i]),features=[]
  for(const k of [0,1,2]){
    const W=model['conv.'+k+'.weight'],bias=model['conv.'+k+'.bias']
    for(let i=0;i<W.length;i++){
      const window=W[i][0].length
      let peak=0
      for(let p=0;p<=56-window;p++){
        let val=bias[i]
        for(let d=0;d<24;d++)for(let offset=0;offset<window;offset++)val+=emb[p+offset][d]*W[i][d][offset]
        peak=Math.max(val,peak)
      }
      features.push(peak)
    }
  }
  const logits=model['head.weight'].map((r,i)=>r.reduce((s,v,j)=>s+v*features[j],model['head.bias'][i]))
  return ['save','query','ask'][logits.indexOf(Math.max(...logits))]
}
