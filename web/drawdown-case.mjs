// Reuse the published source-linked observations; do not transmit selections.
export function mountDrawdownCase(root) {
  const select=root.querySelector('#drawdown-case-asset');
  const fields=[...root.querySelectorAll('[data-case-field]')];
  if(!select||fields.length!==6)return;
  function render(){
    const option=select.selectedOptions[0];
    if(!option||fields.some(node=>typeof option.dataset[node.dataset.caseField]!=='string'))return;
    for(const node of fields)node.textContent=option.dataset[node.dataset.caseField];
  }
  select.addEventListener('change',render); render();
}
if(typeof document!=='undefined'){
  const root=document.getElementById('drawdown-case');if(root)mountDrawdownCase(root);
}
