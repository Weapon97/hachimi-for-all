import { $, icon, esc, api, toast, sample, media, clock } from './shared.js'
const modal = $('#modal')
let previewURL,
  generating = false,
  bank
modal.addEventListener('cancel', (e) => {
  if (generating) e.preventDefault()
})
modal.addEventListener('close', () => {
  $('#sampleAudio').pause()
  $('#sourcePlayer')?.pause()
  if (previewURL) URL.revokeObjectURL(previewURL)
  previewURL = null
})
modal.addEventListener('click', (e) => {
  if (generating) return
  if (e.target.closest('[data-dismiss]')) modal.close()
  if (e.target === modal) {
    const box = modal.getBoundingClientRect()
    if (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom)
      modal.close()
  }
})
function open(type, title, contents) {
  $('#audio').pause()
  document.body.classList.remove('expanded')
  modal.dataset.type = type
  modal.innerHTML = `<div class="modalHead"><h2 id="modalTitle">${title}</h2><button class="icon" data-dismiss aria-label="关闭">${icon('close', 19)}</button></div>${contents}<div class="modalError" role="alert"></div>`
  if (!modal.open) modal.showModal()
}
function error(text) {
  $('.modalError').textContent = text
}
function rename(value, save) {
  open(
    'rename',
    '重命名工程',
    `<form id="rename"><input class="valueInput" aria-label="工程名称" id="newName" required maxlength="80" value="${esc(value)}"><button class="primary">保存</button></form>`,
  )
  $('#newName').select()
  $('#rename').onsubmit = async (e) => {
    e.preventDefault()
    const value = $('#newName').value.trim()
    if (value && (await save(value))) modal.close()
    else error('请输入工程名称')
  }
}
async function samples() {
  open(
    'bank',
    '音源库',
    `<input id="filter" type="search" placeholder="搜索字词、角色或文件名" class="search"><div class="soundList"></div><p id="matches"></p>`,
  )
  $('#filter').focus()
  try {
    bank ??= Object.entries(await api('samples'))
  } catch (e) {
    return error(e.message)
  }
  if (modal.dataset.type !== 'bank') return
  function filter() {
    const q = $('#filter').value.trim().toLowerCase()
    const hits = bank.filter(([name, n]) => (name + n.word + n.voice).toLowerCase().includes(q))
    $('#matches').textContent = hits.length + ' 条原声 · 点击试听'
    $('.soundList').innerHTML =
      hits
        .map(
          ([name, n]) =>
            `<button class="sound" data-sample="${esc(name)}">${icon('play')}<span>${esc(n.word ? n.word + ' · ' + name : name)}<small>${esc(n.voice)}</small></span><span>${n.duration ? esc(n.duration) + ' ms' : ''} ${n.hz ? ' · ' + Math.round(n.hz) + ' Hz' : ''}</span></button>`,
        )
        .join('') || '<p>没有找到这条原声</p>'
  }
  filter()
  $('#filter').oninput = filter
  $('.soundList').onclick = (e) => {
    const el = e.target.closest('button')
    if (!el) return
    $('.sound.active')?.classList.remove('active')
    el.classList.add('active')
    sample(el.dataset.sample)
    $('#sampleAudio').onended = () => el.classList.remove('active')
  }
}
function exportAudio(p) {
  const options = [
    ['mp3', '改唱成品', 'MP3 · 256 kbps'],
    ['mix', '无损混音', 'WAV · 24 bit'],
    ['dry', '人声干声', 'WAV · 无伴奏'],
    ['bed', '伴奏', 'WAV · 无人声'],
    ['plan', '逐字工程', 'JSON · 包含选词、音色和时间'],
  ]
  open(
    'export',
    '导出',
    options
      .map(
        ([type, title, description]) =>
          `<button class="option" data-export="${type}">${icon(type === 'plan' ? 'sliders' : 'wave', 20)}<span>${title}<small>${description}</small></span>${icon('download', 17)}</button>`,
      )
      .join('') + '<p>工程 JSON 与伴奏 WAV 一起保留，方便换设备后继续制作。</p>',
  )
  modal.querySelectorAll('[data-export]').forEach(
    (btn) =>
      (btn.onclick = async () => {
        const type = btn.dataset.export,
          html = btn.innerHTML
        btn.disabled = true
        btn.innerHTML = icon('spin') + '正在导出…'
        try {
          const response = await fetch(media(p, type) + '&download=1')
          if (!response.ok) throw new Error((await response.json()).error)
          const href = URL.createObjectURL(await response.blob())
          const a = document.createElement('a')
          a.href = href
          const file = {
            mp3: '改唱.mp3',
            mix: '混音.wav',
            dry: '干声.wav',
            bed: '伴奏.wav',
            plan: '工程.json',
          }[type]
          a.download = p.name + '-' + file
          a.click()
          setTimeout(() => URL.revokeObjectURL(href), 15000)
          modal.close()
          toast('已导出 ' + a.download)
        } catch (e) {
          error(e.message)
        } finally {
          btn.disabled = false
          btn.innerHTML = html
        }
      }),
  )
}
function help() {
  open(
    'help',
    '从一个「曼」字开始',
    `<p><b>先听一遍</b><br>点击波形跳到想听的位置。切换原唱、改唱、伴奏或干声时，会保留当前进度。</p>
  <p><b>把「曼」拖长</b><br>点歌词里的「曼」，拖动字长。如果空隙不够，会借用同一句下一个字的时长，不会挤到下一句。点「试听本句」听效果。</p>
  <p><b>给整句换词</b><br>点歌词左边的角色头像，选择声线。整句编辑还能自由组合音源里已有的字。高低主要调音高，厚薄主要调音色。</p>
  <p><b>保留喜欢的版本</b><br>每次修改自动保存在本机，点击锁形图标可保护这一句。可以随时撤销或听初稿。导出音频会下载到浏览器的下载目录。</p><button class="primary" data-dismiss>回到工作台</button>`,
  )
}
function keys() {
  open(
    'keys',
    '快捷键',
    [
      ['播放 / 暂停', '空格'],
      ['上一句 / 下一句', '↑  ↓'],
      ['上一个字 / 下一个字', '←  →'],
      ['循环选中句', 'L'],
      ['导入歌曲', '⌘ O'],
      ['撤销', '⌘ Z'],
      ['重做', '⌘ ⇧ Z'],
    ]
      .map(([name, key]) => `<div class="keyLine">${name}<kbd>${key}</kbd></div>`)
      .join('') + '<p>Windows 和 Linux 使用 Ctrl 代替 ⌘。</p>',
  )
}
function importFile(done, initial) {
  if (generating) return
  if (previewURL) URL.revokeObjectURL(previewURL)
  open(
    'import',
    '导入歌曲',
    `<input type="file" id="file" accept="audio/*,.wav,.mp3,.m4a,.flac,.aac" hidden>
    <button id="drop">${icon('upload', 26)}选择音频或拖到这里<small>MP3、WAV、M4A、FLAC · 最大 150 MB</small></button>
    <div id="clip" hidden>
      <div class="fileRow">${icon('note')}<b id="fileName"></b><button id="chooseFile">重新选择</button></div>
      <audio controls id="sourcePlayer"></audio>
      <div class="importChoice">改唱范围<div class="tabs"><button data-scope="full" class="on">整首歌</button><button data-scope="clip">截取片段</button></div></div>
      <div class="formline" id="clipTimes" hidden><label>起点（秒）<input type="number" min="0" step="0.01" id="from" value="0"></label><label>终点（秒）<input type="number" min="3" step="0.01" id="to" value="30"></label></div>
      <div class="importChoice">原唱语言<div class="tabs"><button data-lang="zh" class="on">中文</button><button data-lang="en">英文</button></div></div>
      <button class="primary" id="make">生成整首改唱</button>
    </div><p>建议选择主唱清晰的歌曲。音频只在本机处理。</p>`,
  )
  const player = $('#sourcePlayer'),
    from = $('#from'),
    to = $('#to'),
    file = $('#file')
  let selected,
    full = true,
    lang = 'zh'
  function setScope(whole) {
    full = whole
    $('#clipTimes').hidden = full
    $('#make').textContent = full ? '生成整首改唱' : '生成片段改唱'
    modal.querySelectorAll('[data-scope]').forEach((b) => {
      const active = (b.dataset.scope === 'full') === full
      b.classList.toggle('on', active)
      b.setAttribute('aria-pressed', String(active))
    })
    error('')
    if (player.readyState) player.currentTime = full ? 0 : Number(from.value)
  }
  modal.querySelectorAll('[data-scope]').forEach((b) => {
    b.onclick = () => setScope(b.dataset.scope === 'full')
  })
  function select(f) {
    if (!f) return
    if (f.size > 150 * 1024 * 1024) return error('请选择不超过 150 MB 的文件')
    error('')
    if (previewURL) URL.revokeObjectURL(previewURL)
    selected = f
    $('#fileName').textContent = f.name
    $('#drop').hidden = true
    $('#clip').hidden = false
    from.value = 0
    to.value = 30
    from.removeAttribute('max')
    to.removeAttribute('max')
    setScope(true)
    player.onloadedmetadata = () => {
      if (Number.isFinite(player.duration)) {
        const duration = Math.floor(player.duration * 100) / 100
        to.value = Math.min(duration, 30)
        to.max = duration
        from.max = Math.max(0, duration - 3)
      }
    }
    previewURL = URL.createObjectURL(f)
    player.src = previewURL
  }
  file.onchange = () => select(file.files[0])
  if (initial) select(initial)
  $('#drop').onclick = $('#chooseFile').onclick = () => file.click()
  from.oninput = () => {
    if (+to.value <= +from.value) to.value = Math.min(+from.value + 30, Number(to.max) || Infinity)
  }
  from.onchange = () => {
    if (player.readyState) player.currentTime = Number(from.value)
  }
  player.ontimeupdate = () => {
    if (!full && !player.paused && player.currentTime >= Number(to.value)) player.pause()
  }
  player.onplay = () => {
    if (!full && (player.currentTime < +from.value || player.currentTime >= +to.value))
      player.currentTime = +from.value
  }
  modal.querySelectorAll('[data-lang]').forEach(
    (b) =>
      (b.onclick = () => {
        lang = b.dataset.lang
        modal.querySelectorAll('[data-lang]').forEach((option) => option.classList.toggle('on', option === b))
      }),
  )
  $('#make').onclick = async () => {
    const query = new URLSearchParams({ name: selected.name, lang })
    let range = '整首歌'
    if (!full) {
      const start = from.valueAsNumber,
        end = to.valueAsNumber
      if (!(start >= 0 && end - start >= 3) || end > player.duration + 0.02)
        return error('请在歌曲范围内选取至少 3 秒')
      query.set('start', start)
      query.set('end', end)
      range = clock(start) + ' – ' + clock(end)
    } else if (Number.isFinite(player.duration)) {
      if (player.duration < 3) return error('歌曲需要至少 3 秒')
      range += ' · ' + clock(player.duration)
    }
    generating = true
    player.pause()
    open(
      'busy',
      '生成改唱初稿',
      `<div class="processing">${icon('spin', 36)}<h3 id="stage">读取音频</h3><p>${esc(selected.name)} · ${range}</p><progress aria-label="当前步骤进度"></progress><p id="detail">生成期间请保持页面打开</p></div>`,
    )
    $('[data-dismiss]').hidden = true
    try {
      const r = await fetch('/api/import?' + query, {
        method: 'POST',
        body: selected,
        headers: { 'X-Studio': '1' },
      })
      if (!r.ok) throw new Error((await r.json()).error)
      const reader = r.body.pipeThrough(new TextDecoderStream()).getReader()
      let rest = '',
        id
      while (true) {
        const chunk = await reader.read()
        if (chunk.done) break
        const lines = (rest + chunk.value).split('\n')
        rest = lines.pop()
        for (const line of lines) {
          const event = JSON.parse(line)
          if (event.error) throw new Error(event.error)
          if (event.id) id = event.id
          if (event.stage) {
            $('#stage').textContent = event.stage
            $('progress').removeAttribute('value')
            $('#detail').textContent = '生成期间请保持页面打开'
          }
          if (event.total) {
            $('progress').max = event.total
            $('progress').value = event.done
            $('#detail').textContent = '已处理 ' + event.done + ' / ' + event.total + ' 段'
          }
        }
      }
      if (!id) throw new Error('生成中断，请检查工作台服务')
      modal.close()
      await done(id)
      toast('已生成改唱初稿')
    } catch (e) {
      generating = false
      importFile(done, selected)
      error(e.message)
    } finally {
      generating = false
    }
  }
}
export const dialogs = { open, help, keys, samples, rename, export: exportAudio, importFile }
