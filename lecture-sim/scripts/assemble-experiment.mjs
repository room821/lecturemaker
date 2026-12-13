// Receives an imported materials module. No CDN, no UI or subject-specific formula.
export function assemble({kit,run},{steps,vary,geometry}){
 if(!steps?.length)throw new Error('계산 단계 필요');
 const chain=steps.map(({id,values={},from},i)=>{
  const model=kit.models.find(m=>m.id===id);
  if(!model)throw new Error('unknown model '+id);
  if(i===0&&from!==undefined)throw new Error('첫 단계 연결 불가');
  if(i){
   const prev=kit.models.find(m=>m.id===steps[i-1].id).output;
   const input=model.inputs.find(v=>v.key===from);
   if(!input||prev.key!==from||prev.unit!==input.unit||Object.hasOwn(values,from))throw new Error('연결 변수 또는 단위 불일치');
  }
  return {model,from,values:{...values}};
 });
 const variable=chain[0].model.inputs.find(v=>v.key===vary);
 if(!variable||Object.hasOwn(chain[0].values,vary))throw new Error('독립 변수 설정 오류');
 function sample(x){
  if(!Number.isFinite(x))throw new TypeError('유한한 입력값 필요');
  const trace=[];
  for(const {model,from,values} of chain){
   const result=run(model.id,{...values,[from??vary]:from?trace.at(-1).value:x});
   if(geometry)for(const id of model.tools??[])geometry.checkFit(id,result.inputs);
   trace.push(result);
  }
  return {x,y:trace.at(-1).value,trace,origin:'calculated'};
 }
 const models=chain.map(s=>s.model);
 return {variable,output:models.at(-1).output,models,sample,
  sweep:values=>values.map(sample),
  tools:[...new Set(models.flatMap(m=>m.tools||[]))]};
}
