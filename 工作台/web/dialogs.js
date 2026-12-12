import { $, icon, esc, api, toast, sample, media, clock, events } from './shared.js'
const modal = $('#modal')
let previewURL,
  generating = false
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
async function samples(library, add, setup) {
  open(
    'bank',
    '音源库',
    `<div class="bankTools">
      <div class="tabs"><button id="allVoices" class="on">全部</button><button id="myVoices">我的声音</button></div>
      <button id="addVoice">${icon('plus', 16)}添加声音</button>
    </div>
    <input id="filter" type="search" placeholder="搜索字词、角色或文件名" class="search"><div class="soundList"></div>
    <div class="bankFoot"><p id="matches"></p>${library.setup.bank ? '' : '<button id="addBank">导入经典音源包</button>'}</div>`,
  )
  $('#matches').after($('#bankHint .bankLink').cloneNode(true))
  $('#addVoice').onclick = () => add()
  if ($('#addBank'))
    $('#addBank').onclick = () => {
      modal.close()
      setup()
    }
  $('#filter').focus()
  let bank,
    mine = false
  const playable = new Map()
  for (const [role, words] of Object.entries(library.voices)) {
    for (const [word, names] of Object.entries(words)) {
      for (const name of names) {
        const entry = playable.get(name) || { word, roles: [] }
        entry.roles.push(role)
        playable.set(name, entry)
      }
    }
  }
  try {
    const samples = await api('samples')
    bank = [...new Set([...playable.keys(), ...Object.keys(samples)])]
      .filter((name) => samples[name])
      .map((name) => {
        const info = samples[name]
        const entry = playable.get(name)
        const word = entry?.word || info.word
        const role = entry?.roles.join('、') || info.voice
        const label = info.personal ? word + ' · ' + role : word ? word + ' · ' + name : name
        const description = info.personal
          ? info.hz
            ? '我的声音 · 旋律'
            : '我的声音 · 节奏'
          : entry
            ? role
            : '仅试听'
        return { name, info, label, description, search: (label + role).toLowerCase() }
      })
  } catch (e) {
    return error(e.message)
  }
  if (modal.dataset.type !== 'bank') return
  function filter() {
    const q = $('#filter').value.trim().toLowerCase()
    const hits = bank.filter(({ info, search }) => (!mine || info.personal) && search.includes(q))
    $('#matches').textContent = hits.length ? hits.length + ' 条原声 · 点击试听' : ''
    if (!bank.length && !mine && !q) {
      $('.soundList').innerHTML =
        '<p>登录夸克，下载 ha ji mi.zip，再拖到这里，无需解压。也可以点「添加声音」使用自己的录音。</p>'
      return
    }
    $('.soundList').innerHTML =
      hits
        .map(
          ({ name, info: n, label, description }) =>
            `<button class="sound" data-sample="${esc(name)}">${icon('play')}<span>${esc(label)}<small>${esc(description)}</small></span><span>${n.duration ? esc(n.duration) + ' ms' : ''} ${n.hz ? ' · ' + Math.round(n.hz) + ' Hz' : ''}</span></button>`,
        )
        .join('') ||
      (mine && !q ? '<p>点「添加声音」，把录音里的一个字变成可唱的音源。</p>' : '<p>没有找到这条原声</p>')
  }
  filter()
  for (const tab of [$('#myVoices'), $('#allVoices')])
    tab.onclick = () => {
      mine = tab.id === 'myVoices'
      $('#myVoices').classList.toggle('on', mine)
      $('#allVoices').classList.toggle('on', !mine)
      filter()
    }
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
      .join('') + '<p>换设备继续制作时，请连同本地工程、伴奏和音源一起备份。JSON 不含录音。</p>',
  )
  modal.querySelectorAll('[data-export]').forEach(
    (btn) =>
      (btn.onclick = async () => {
        const type = btn.dataset.export,
          html = btn.innerHTML
        btn.disabled = true
        btn.innerHTML = icon('spin') + '正在导出…'
        try {
          if (window.hachimiDesktop) {
            const result = await api('export/' + p.id + '/' + type + '?v=' + p.version, {})
            modal.close()
            toast('已保存到「下载/人人哈吉米」：' + result.name)
            return
          }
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
  <p><b>让自己的录音唱</b><br>点「添加声音」，截一个字，先听原声，再试唱。给它起个角色名、填上对应的字。想让同一个角色多唱几个字，保存时用同一个角色名。</p>
  <p><b>保留喜欢的版本</b><br>每次修改自动保存在本机，点击锁形图标可保护这一句。可以随时撤销或听初稿。导出的文件会保存到${window.hachimiDesktop ? '「下载/人人哈吉米」' : '浏览器的下载目录'}。</p><button class="primary" data-dismiss>回到工作台</button>`,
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
function importFile(done, library, initial) {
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
      ${
        library.personal.length
          ? `<label class="importChoice">改唱声线<select id="importVoice" class="select">
        ${library.setup.bank ? '<option value="">经典角色轮唱</option>' : ''}
        ${library.personal.map((role) => `<option value="${esc(role)}">${esc(role)} · ${esc(Object.keys(library.voices[role]).join('').slice(0, 8))}</option>`).join('')}
      </select></label>`
          : ''
      }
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
    if ($('#importVoice')?.value) query.set('role', $('#importVoice').value)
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
      let id
      for await (const event of events(r)) {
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
      if (!id) throw new Error('生成中断，请检查工作台服务')
      modal.close()
      await done(id)
      toast('已生成改唱初稿')
    } catch (e) {
      generating = false
      importFile(done, library, selected)
      error(e.message)
    } finally {
      generating = false
    }
  }
}
export const dialogs = { open, help, keys, samples, rename, export: exportAudio, importFile }
