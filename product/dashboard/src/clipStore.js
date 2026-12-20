export function defaults() {
  try {
    const value = JSON.parse(localStorage.getItem('clipn.editor.v1'));
    if (['vertical','square','horizontal'].includes(value?.format) &&
        ['cover','contain'].includes(value.fit)) return value;
  } catch { /* Storage can be disabled. */ }
  return {format:'vertical', fit:'contain', save:false};
}

export async function library(action, value) {
  const db = await new Promise((resolve,reject)=>{
    const open = indexedDB.open('clipn.exports',1);
    open.onupgradeneeded = ()=>open.result.createObjectStore('clips',{keyPath:'id'});
    open.onsuccess = ()=>resolve(open.result);
    open.onerror = ()=>reject(open.error);
  });
  try {
    return await new Promise((resolve,reject)=>{
      const tx=db.transaction('clips',action==='list'?'readonly':'readwrite');
      const clips=tx.objectStore('clips');
      const request=action==='list'?clips.getAll():action==='remove'?clips.delete(value):clips.put(value);
      tx.oncomplete=()=>resolve(request.result);
      tx.onabort=()=>reject(tx.error);
    });
  } finally { db.close(); }
}
