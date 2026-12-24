const $ = selector => document.querySelector(selector);
const model = $('#model'), start = $('#start'), file = $('#file'), drop = $('#drop');
const progress = $('progress'), dialog = $('#download'), statusLine = $('#status');
const labels = {
  tiny: ['Tiny','Çok hızlı'], base: ['Base','Hızlı'],
  small: ['Small','Orta'], 'large-v3-turbo': ['Large v3 Turbo','Hızlı']
};
for (const name of ['medium','large-v1','large-v2','large-v2-q5_0','large-v3','large-v3-q5_0','large-v3-turbo-q5_0']) {
  labels[name] = [name.replace('large','Large').replace('medium','Medium').replaceAll('-',' '),name.includes('turbo')?'Hızlı':'Yavaş'];
}
labels.parakeet = ['Parakeet TDT v3 · INT8','Ölçerek karşılaştır'];
labels.vosk = ['Vosk Small DE 0.15','Ölçerek karşılaştır'];
const supported = name => name === 'vosk' ? $('#lang').value === 'de' : name !== 'parakeet' || $('#lang').value !== 'tr';
const seconds = n => Math.floor(n/60)+' dk '+(n%60).toFixed(1)+' sn';
async function historyTable() {
  const runs = await (await fetch('/history')).json();
  $('#runs').replaceChildren();
  for (const r of runs) {
    const row = $('#runs').insertRow();
    for (const value of [new Date(r.date*1000).toLocaleString('tr-TR'),labels[r.model][0],seconds(r.duration),seconds(r.seconds),r.speed+'×',r.words])
      row.insertCell().textContent = value;
  }
  if (!runs.length) {
    const cell = $('#runs').insertRow().insertCell();
    cell.colSpan = 6;
    cell.textContent = 'İlk transkripsiyonun ardından süre ve hız burada görünecek.';
  }
}
let models, audioFile, busy = false;
const selected = new Set();
const current = () => models.find(item => item.name === model.value);
function update() {
  for (const option of model.options) option.disabled = !supported(option.value);
  if (!supported(model.value)) model.value = 'large-v3-turbo';
  const item = current();
  $('#state').textContent = (item.ready ? '✓ Mac’te hazır' : '↓ İndirilecek') + ' · ' + item.size;
  start.textContent = item.ready ? 'Metne çevir →' : 'İndir ve metne çevir →';
  start.disabled = busy || !audioFile;
  for (const row of $('#choices').rows) {
    const check = row.querySelector('input');
    if (!supported(row.dataset.name)) selected.delete(row.dataset.name);
    check.checked = selected.has(row.dataset.name);
    check.disabled = busy || !supported(row.dataset.name);
    const remove = row.querySelector('.remove, .download');
    if (remove) remove.disabled = busy;
    row.classList.toggle('selected', row.dataset.name === model.value);
    row.querySelector('button').disabled = busy || !supported(row.dataset.name);
  }
  $('#count').textContent = selected.size+' model seçildi · '+(audioFile ? audioFile.name : 'Önce bir kayıt seç');
  $('#batch').disabled = busy || selected.size < 2 || !audioFile;
}
async function refresh() {
  await historyTable();
  models = await (await fetch('/models')).json();
  const choice = model.value || 'large-v3-turbo';
  model.replaceChildren();
  $('#choices').replaceChildren();
  for (const item of models) {
    const [title, speed] = labels[item.name];
    const family = item.name === 'vosk' ? 'Alpha Cephei · Vosk' : item.name === 'parakeet' ? 'NVIDIA · sherpa-onnx' : 'OpenAI · whisper.cpp';
    let group = Array.from(model.children).find(g=>g.label === family);
    if (!group) {
      group = document.createElement('optgroup');
      group.label = family;
      model.append(group);
    }
    group.append(new Option(title,item.name));
    const row = $('#choices').insertRow();
    row.dataset.name = item.name;
    const check = document.createElement('input');
    check.type = 'checkbox';
    check.value = item.name;
    check.setAttribute('aria-label',title);
    check.onchange = () => {
      if (check.checked) selected.add(item.name);
      else selected.delete(item.name);
      update();
    };
    row.insertCell().append(check);
    const button = document.createElement('button');
    button.textContent = title;
    button.onclick = () => {
      model.value = item.name;
      update();
      model.focus();
    };
    row.insertCell().append(button);
    for (const value of [item.size,speed,item.speed ? item.speed+'×':'Ölçülmedi',item.ready?'✓ Hazır':'İndirilmedi'])
      row.insertCell().textContent = value;
    const actions = row.insertCell();
    if (item.ready) {
      const remove = document.createElement('button');
      remove.className = 'remove';
      remove.textContent = 'Sil';
      remove.setAttribute('aria-label',title+' modelini sil');
      remove.onclick = () => askRemoval(item);
      actions.append(remove);
    } else {
      const button = document.createElement('button');
      button.className = 'download';
      button.textContent = 'İndir';
      button.setAttribute('aria-label',title+' modelini indir');
      button.onclick = () => downloadOnly(item,row.cells[5]);
      actions.append(button);
    }
  }
  model.value = choice;
  update();
}
model.onchange = update;
$('#lang').onchange = update;
function selectFile(f) {
  if (!f || busy) return;
  if (!f.size || f.size > 4*1024**3) {
    statusLine.textContent = 'Boş olmayan, en fazla 4 GB bir kayıt seçin.';
    return;
  }
  audioFile = f;
  $('#parallel').hidden = true;
  const player = $('audio');
  URL.revokeObjectURL(player.src);
  player.src = URL.createObjectURL(f);
  player.hidden = false;
  $('#filename').textContent = f.name;
  $('#choose').textContent = 'Dosyayı değiştir';
  $('#results').hidden = true;
  statusLine.textContent = '';
  update();
}
drop.onclick = () => file.click();
file.onchange = () => selectFile(file.files[0]);
drop.ondragover = event => event.preventDefault();
drop.ondrop = event => {
  event.preventDefault();
  selectFile(event.dataTransfer.files[0]);
};
function display(result) {
  const area = $('#results');
  area.hidden = false;
  $('article').textContent = result.text || 'Konuşma algılanmadı.';
  const exports = $('#exports');
  exports.replaceChildren();
  const md = result.segments.map(s => '['+Math.floor(s.start/60)+':'+String(Math.floor(s.start%60)).padStart(2,'0')+'] '+s.text).join('\n\n');
  const r = result.stats;
  const title = model.selectedOptions[0].parentElement.label+' · '+labels[r.model][0];
  $('#stats').textContent = title+' · Kayıt '+seconds(r.duration)+' · İşlem '+seconds(r.seconds)+' · '+r.speed+'× · '+r.words+' kelime';
  const format = document.createElement('select');
  format.setAttribute('aria-label','Çıktı biçimi');
  for (const type of ['pdf','docx','txt','md','json']) format.add(new Option(type.toUpperCase(),type));
  const save = document.createElement('button');
  save.textContent = 'Transkripti indir ↓';
  save.onclick = async () => {
    const type = format.value;
    const link = document.createElement('a');
    link.download = 'transkript-'+r.model+'.'+type;
    try {
      let blob;
      if (['pdf','docx'].includes(type)) {
        const response = await fetch('/'+type,{method:'POST',body:title+'\n\n'+result.text});
        if (!response.ok) throw Error();
        blob = await response.blob();
      } else {
        blob = new Blob([{txt:result.text,md,json:JSON.stringify(result,null,2)}[type]],{type:'text/plain;charset=utf-8'});
      }
      link.href = URL.createObjectURL(blob);
      link.click();
      setTimeout(()=>URL.revokeObjectURL(link.href),30000);
    } catch { statusLine.textContent='Dosya oluşturulamadı. Başka bir biçim deneyin.'; }
  };
  exports.append(format,save,'Tarayıcının indirme klasörüne kaydedilir.');
  area.scrollIntoView();
}
function handle(event, card) {
  if (event.error) throw Error(event.error);
  progress.hidden = event.stage !== 'download';
  if (event.stage === 'download') {
    progress.max = event.total || 1;
    if (event.total) progress.value = event.done;
    else progress.removeAttribute('value');
    statusLine.textContent = 'Model indiriliyor · '+Math.floor(event.done/1048576)+' MiB / '+current().size+' · Ardından kayıt işlenecek.';
  }
  if (event.stage === 'ready') statusLine.textContent = 'Model hazır. Şimdi ses kaydı işlenecek…';
  if (event.stage === 'running') statusLine.textContent = 'Kayıt Mac’te işleniyor…';
  if (event.result) {
    statusLine.textContent = 'Tamamlandı · '+event.result.transcription_time_seconds+' sn';
    if (!card) return display(event.result);
    const r = event.result.stats;
    card.querySelector('p').textContent = r.seconds+' sn · '+r.speed+'× · '+r.words+' kelime';
    card.querySelector('article').textContent = event.result.text || 'Konuşma algılanmadı.';
    card.dataset.time = r.seconds;
  }
}
async function downloadOnly(item, cell) {
  if (busy) return;
  busy = model.disabled = drop.disabled = $('#lang').disabled = true;
  update();
  const bar = document.createElement('progress');
  const message = document.createElement('span');
  bar.setAttribute('aria-label',labels[item.name][0]+' indirme ilerlemesi');
  message.textContent = 'Bağlanıyor…';
  cell.setAttribute('aria-live','polite');
  cell.replaceChildren(message,bar);
  let ready = false;
  try {
    const response = await fetch('/download-model?'+new URLSearchParams({model:item.name}),{method:'POST'});
    if (!response.ok) throw Error(response.status===409?'Başka bir işlem sürüyor.':'İndirme başlatılamadı.');
    await readEvents(response,event=>{
      if (event.error) throw Error(event.error);
      if (event.stage === 'ready') ready = true;
      if (event.stage !== 'download') return;
      const amount = (event.done/1048576).toFixed(1)+' MiB';
      message.textContent = amount;
      if (event.total) {
        bar.max = event.total;
        bar.value = event.done;
        message.textContent = '%'+Math.floor(100*event.done/event.total)+' · '+amount;
      }
    });
    if (!ready) throw Error('İndirme yarıda kaldı.');
    statusLine.textContent = labels[item.name][0]+' Mac’te hazır.';
  } catch (error) {
    statusLine.textContent = error.message;
    cell.textContent = error.message;
    return;
  } finally {
    busy = model.disabled = drop.disabled = $('#lang').disabled = false;
    update();
  }
  item.ready = true;
  await refresh();
}

async function readEvents(response, receive) {
  let buffer = '';
  for await (const chunk of response.body.pipeThrough(new TextDecoderStream())) {
    const lines = (buffer+chunk).split('\n');
    buffer = lines.pop();
    for (const line of lines) await receive(JSON.parse(line));
  }
  if (buffer.trim()) await receive(JSON.parse(buffer));
}

let queue = [];
function prepare(names) {
  queue = names;
  const missing = models.filter(m=>names.includes(m.name) && !m.ready);
  if (!missing.length) return run(false);
  $('#warning').textContent = missing.map(m=>labels[m.name][0]+' ('+m.size+')').join(', ')+' indirilecek. Her model hazır olduğunda aynı kayıt sırayla işlenecek.';
  dialog.returnValue = 'cancel';
  dialog.showModal();
}
start.onclick = () => prepare([model.value]);
$('#batch').onclick = () => prepare([...selected]);
dialog.onclose = () => { if (dialog.returnValue === 'yes') run(true); };
async function run(approved) {
  const original = model.value;
  const area = $('#parallel');
  area.hidden = queue.length === 1;
  $('#columns').replaceChildren();
  const cards = queue.map(name=>{
    const card = document.createElement('div');
    card.innerHTML = '<h3></h3><p>Sırada</p><article></article>';
    card.querySelector('h3').textContent = labels[name][0];
    $('#columns').append(card);
    return card;
  });
  const summary = $('#summary');
  summary.textContent = 'Karşılaştırma · '+audioFile.name;
  if (!area.hidden) area.scrollIntoView();
  busy = true;
  model.disabled = drop.disabled = $('#lang').disabled = true;
  update();
  $('#results').hidden = true;
  statusLine.textContent = 'Kayıt hazırlanıyor…';
  try {
    for (const [index,name] of queue.entries()) {
      model.value = name;
      update();
      const card = cards[index];
      card.scrollIntoView({block:'nearest',inline:'nearest'});
      const state = card.querySelector('p');
      state.textContent = 'Hazırlanıyor…';
      try {
    const params = new URLSearchParams({model:model.value,lang:$('#lang').value,approve:approved?'yes':'no'});
    const response = await fetch('/run?'+params,{method:'POST',body:audioFile});
    if (!response.ok) throw Error(response.status===409?'Başka bir işlem sürüyor.':'Dosya işlenemedi.');
    await readEvents(response,async event=>{
      handle(event, queue.length > 1 ? card : null);
      if (!event.result) state.textContent = statusLine.textContent;
      if (event.stage === 'ready') await refresh();
    });
    if (!card.dataset.time && queue.length > 1) throw Error('İşlem yarıda kaldı.');
      } catch (error) {
        state.textContent = statusLine.textContent = error.message;
      }
    }
    if (queue.length > 1) {
      const completed = cards.filter(c=>c.dataset.time);
      summary.textContent = audioFile.name+' · '+completed.length+'/'+queue.length+' tamamlandı';
      statusLine.textContent = summary.textContent;
      if (completed.length > 1) {
        const fastest = Math.min(...completed.map(c=>Number(c.dataset.time)));
        if (fastest > 0) for (const card of completed) {
          card.querySelector('p').textContent += Number(card.dataset.time) === fastest ? ' · En hızlı' : ' · '+(card.dataset.time/fastest).toFixed(2)+' kat süre';
        }
      }
      area.scrollIntoView();
    }
  } finally {
    progress.hidden = true;
    model.value = original;
    busy = model.disabled = drop.disabled = $('#lang').disabled = false;
    await refresh();
  }
}
refresh().catch(()=>statusLine.textContent='Yerel sunucuya bağlanılamadı.');
const ctx = $('canvas').getContext('2d');
const dark = document.documentElement.className==='dark';
for(let x=0;x<1120;x+=10){
  const y = 6+Math.abs(Math.sin(x*.017)*Math.cos(x*.008))*95*(.35+.65*Math.sin(x*31)**2);
  ctx.strokeStyle = dark?'#c2ff76':x<610?'#ed644f':'#163c39';
  ctx.lineWidth=5;
  ctx.lineCap='round';
  ctx.beginPath();
  ctx.moveTo(x,110-y);
  ctx.lineTo(x,110+y);
  ctx.stroke();
}

const removal = $('#remove');
function askRemoval(item) {
  removal.returnValue = 'cancel';
  removal.querySelector('p').textContent = labels[item.name][0]+' ('+item.size+') Çöp Sepeti’ne taşınacak. Bu modeli tekrar kullanmak için yeniden indirmen gerekecek. İşlem geçmişin korunacak.';
  removal.onclose = async () => {
    if (removal.returnValue !== 'yes' || busy) return;
    busy = model.disabled = drop.disabled = $('#lang').disabled = true;
    update();
    try {
      const response = await fetch('/remove-model?'+new URLSearchParams({model:item.name}),{method:'POST'});
      const result = await response.json();
      if (!response.ok) throw Error(result.error);
      selected.delete(item.name);
      statusLine.textContent = labels[item.name][0]+' Çöp Sepeti’ne taşındı.';
    } catch (error) {
      statusLine.textContent = error.message;
    } finally {
      busy = model.disabled = drop.disabled = $('#lang').disabled = false;
      await refresh();
    }
  };
  removal.showModal();
}
