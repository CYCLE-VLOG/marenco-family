// The photo archive (photos/gallery.html) is served only from the local/tailnet copy of the
// site: the `photos` path is a gitignored symlink to the library and is absent from the
// published build, so the entry is dropped anywhere that is not localhost or the tailnet.
const localOnlyPhotos=/^(localhost|127\.0\.0\.1|.+\.ts\.net)$/i.test(location.hostname)
  ?[['photos/gallery.html','Photo archive']]:[];
// "Home": The Name on the Door story front page (door/index.html) from anywhere on the
// site — explorer, book, wallchart and the Door pages alike. The pill shows only while
// that page is open.
function archiveHome() {
  const nav=document.querySelector('#tabs[data-root]');
  const root=nav?nav.dataset.root:'';
  const on=/\/door\/(index\.html)?$/.test(location.pathname);
  return `<a class="home${on?' current':''}" href="${root}door/index.html"${on?' aria-current="page"':''}>Home</a>`;
}
function archiveMenus(group, controls='') {
  return archiveHome()+group('Explore Lineage',[['tree','Traditional Tree'],['fan','Fan Lineage'],['people','People directory']])+
    group('Story',[['door/films.html#marencos','The Story of the Marencos'],['door/films.html#mathiases','The Story of the Mathiases'],['stories','Family stories'],['book.html','Family book']])+
    group('Map',[['places','Places & migration']])+group('Timeline',[['timeline','Family events']])+
    group('Archives',[['home','Family archive'],['door/letters.html','Letters'],['documents','Photos & papers'],['sources','Sources'],...localOnlyPhotos])+
    '<span class="push"></span>'+controls+group('Export',[['family-book.pdf','Family book · PDF'],['family-wallchart.pdf','Wall chart · PDF'],['family.ged','Family tree · GEDCOM']],'export');
}
document.addEventListener('click',e=>{
  document.querySelectorAll('#tabs details[open]').forEach(m=>{if(!m.contains(e.target)||e.target.closest('a'))m.open=false});
  const s=e.target.closest('#tabs summary');
  if(s) requestAnimationFrame(()=>{const menu=s.nextElementSibling;menu.style.translate='';const r=menu.getBoundingClientRect();menu.style.translate=Math.max(5-r.left,Math.min(0,innerWidth-5-r.right))+'px'});
});
document.addEventListener('keydown',e=>{if(e.key==='Escape') document.querySelectorAll('#tabs details[open]').forEach(m=>m.open=false)});

(() => {
  const nav=document.querySelector('#tabs[data-root]');
  if(!nav)return;
  // The Home page (door/index.html) carries no menu at all: just the page and the
  // "back to family tree" link in the header.
  if(/\/door\/(index\.html)?$/.test(location.pathname)){nav.remove();return;}
  const root=nav.dataset.root;
  const group=(title,items,cls='')=>`<details class="${cls}"><summary>${title}</summary><div class="menu">${items.map(([id,label])=>{
    const url=root+(id.includes('.')?id:'index.html#'+id);
    return `<a href="${url}" ${cls==='export'?'download':''}>${label}</a>`;
  }).join('')}</div></details>`;
  nav.innerHTML=archiveMenus(group);
})();
