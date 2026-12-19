// Copy exactly the currently displayed text, without exporting or uploading it.
export function addCopyButton(pre){
 const wrapper=document.createElement('div');wrapper.className='copy-panel';
 const toolbar=document.createElement('div');toolbar.className='copy-toolbar';
 const feedback=document.createElement('span');feedback.className='copy-feedback';feedback.setAttribute('role','status');
 const button=document.createElement('button');button.type='button';button.className='copy-button';button.textContent='⧉ Kopieren';button.title='Inhalt in die Zwischenablage kopieren';
 toolbar.append(feedback,button);pre.before(wrapper);wrapper.append(toolbar,pre);
 button.onclick=async()=>{
  const text=pre.textContent;
  if(!text){feedback.textContent='Noch kein Inhalt.';return;}
  try{await navigator.clipboard.writeText(text);feedback.textContent='Kopiert.';}
  catch{
   // Clipboard permissions vary by browser. Never report success without a copy.
   const selection=window.getSelection();const range=document.createRange();range.selectNodeContents(pre);selection.removeAllRanges();selection.addRange(range);
   feedback.textContent='Kopieren nicht erlaubt – Text markiert, bitte manuell kopieren.';
  }
 };
 return button;
}
