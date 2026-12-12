import { $, all, icon, esc, cover, avatar, clock, clamp, fillRange, api, toast, sample } from './shared.js'
import { player } from './player.js'
import { dialogs } from './dialogs.js'
import { needsSetup, setupView } from './resources.js'
import { addVoice } from './voice.js'

let library,
  project,
  lines = [],
  line = 0,
  at = 0,
  mode = 'word',
  writing = false,
  loading = false
const current = () => lines[line]
const selected = () => current()[at]
const number = () => String(current()[0].phrase)
const locked = () => project.locks.includes(number())
const original = () => project.original.filter((n) => String(n.phrase) === number())
const mobile = () => matchMedia('(max-width:900px)').matches
const modal = $('#modal')
const editor = $('#controls')
const lyricList = $('#lyrics')
const songSearch = $('#songSearch')
const changed = (a, b) =>
  !b || ['word', 'role', 'sample', 'pitch', 'start', 'length', 'tone', 'gain'].some((k) => a[k] !== b[k])
const titleOf = (notes) => notes.map((n) => n.word).join('')

all('[data-icon]').forEach((el) => {
  el.insertAdjacentHTML('afterbegin', icon(el.dataset.icon))
  if (el.title) el.setAttribute('aria-label', el.title)
})
function projects() {
  const query = songSearch.value.trim().toLowerCase()
  $('#songs').innerHTML =
    library.songs
      .filter((p) => p.name.toLowerCase().includes(query))
      .map((p) => {
        const active = project?.id === p.id
        return `<button class="project ${active ? 'on' : ''}" data-song="${p.id}" title="${esc(p.name)}"><img src="/${cover(p.id)}" alt=""><span>${esc(p.name)}</span>${active ? '<i class="eq"><b></b><b></b><b></b></i>' : ''}</button>`
      })
      .join('') || '<p>' + (query ? '未找到工程' : '还没有工程') + '</p>'
  $('#total').textContent = library.count
}
async function load(id) {
  if (writing || loading) return
  loading = true
  player.pause()
  document.body.classList.remove('expanded', 'editing')
  try {
    project = await api('project/' + id)
    localStorage.setItem('studio:last', id)
    at = 0
    line = 0
    mode = 'word'
    viewBefore = 0
    $('#resources').hidden = true
    $('#empty').hidden = true
    $('#desk').hidden = false
    lyricList.scrollTop = 0
    render(true)
  } catch (e) {
    toast(e.message)
  } finally {
    loading = false
  }
}
async function refreshLibrary() {
  library = await api('library')
  projects()
}
async function init(id) {
  try {
    await refreshLibrary()
    if (needsSetup(library) && (!library.songs.length || !$('#resources').hidden)) {
      showSetup()
      return
    }
    $('#resources').hidden = true
    if (!library.songs.length) {
      $('#empty').hidden = false
      return
    }
    const last = id || localStorage.getItem('studio:last')
    await load(library.songs.some((s) => s.id === last) ? last : library.songs[0].id)
  } catch (e) {
    toast(e.message)
  }
}
function render(reset = false) {
  const p = project
  lines = []
  for (const n of p.plan.notes) {
    if (lines.at(-1)?.[0].phrase !== n.phrase) lines.push([])
    lines.at(-1).push(n)
  }
  at = Math.min(at, current().length - 1)
  const meta = library.songs.find((s) => s.id === p.id)
  meta.name = p.name
  projects()
  document.title = p.name + ' · 人人哈吉米'
  $('#title').textContent = p.name
  $('#cover').src = '/' + cover(p.id)
  $('#sub').innerHTML =
    (p.artist ? esc(p.artist) + '<i></i>' : '') +
    icon('beat', 14) +
    ' ' +
    Number((60 / p.plan.beat).toFixed(1)) +
    ' BPM'
  $('#saveState').innerHTML = icon('saved', 16) + '已自动保存'
  $('#lineCount').textContent = lines.length + ' 句'
  $('#undo').disabled = !p.undo
  $('#redo').disabled = !p.redo
  $('#export').disabled = false
  lyricList.innerHTML = lines
    .map((row, i) => {
      const phrase = String(row[0].phrase)
      const orig = p.original.filter((n) => String(n.phrase) === phrase)
      const lock = p.locks.includes(phrase)
      const singer = row.every((n) => n.role === row[0].role) ? row[0].role : '混合'
      const content = row
        .map(
          (n, j) =>
            `<button class="word ${changed(n, orig[j]) ? 'touched' : ''}" data-word="${j}" aria-label="第 ${i + 1} 句，第 ${j + 1} 字 ${esc(n.word)}" title="${esc(n.role)} · ${Math.round(n.length * 1000)} 毫秒">${esc(n.word)}</button>`,
        )
        .join('')
      return `<div class="lyric" data-row="${i}"><button class="start" data-row-action="play" title="播放第 ${i + 1} 句"><span>${clock(row[0].start)}</span>${icon('play', 16)}</button>
      <button class="singer" data-row-action="voice" title="${esc(singer)} · 整句换词或换声线">${avatar(singer)}<span>${esc(singer)}</span>${icon('down', 13)}</button>
      <div class="words">${content}</div>
      <div class="rowActions"><button class="icon" data-row-action="edit" title="编辑整句">${icon('rename')}</button>
      <button class="icon ${lock ? 'locked' : ''}" data-row-action="lock" title="${lock ? '解锁' : '锁定'}本句">${icon(lock ? 'lock' : 'unlock')}</button></div></div>`
    })
    .join('')
  mark()
  panel()
  player.load(p, reset)
}
function mark() {
  $('.lyric.here')?.classList.remove('here')
  $('.word.selected')?.classList.remove('selected')
  const row = lyricList.children[line]
  row.classList.add('here')
  row.querySelectorAll('.word')[at].classList.add('selected')
}
function jump(i, j = 0, focus = false) {
  if (!project || writing || i < 0 || i >= lines.length) return
  line = i
  at = j
  mark()
  panel()
  player.seekTo(Math.max(0, selected().start - 0.1))
  if (focus) document.body.classList.add('editing')
  lyricList.children[line].scrollIntoView({ block: 'nearest' })
}
let viewBefore = 0
function panel() {
  const row = current(),
    n = selected(),
    isLine = mode === 'line',
    orig = original()
  const next = project.plan.notes[project.plan.notes.indexOf(n) + 1]
  const previous = project.plan.notes[project.plan.notes.indexOf(n) - 1]
  const nextNext = project.plan.notes[project.plan.notes.indexOf(n) + 2]
  const gapEnd = next?.start ?? project.duration
  const same = next?.phrase === n.phrase
  const limit = same ? Math.min(next.start + next.length - 0.09, nextNext?.start ?? Infinity) : gapEnd
  const maxMs = Math.floor(1000 * (limit - n.start) + 0.01)
  const candidates = library.voices[n.role]?.[n.word] || [],
    disabled = locked()
  const leftEdge = previous ? previous.start + previous.length : 0
  const changedLine = project.changed.includes(number())
  $('#reset').disabled = disabled || !changedLine
  $('#draft').disabled = !changedLine
  all('[data-mode]').forEach((b) => b.classList.toggle('on', b.dataset.mode === mode))
  const melody = isLine ? row : [n]
  const bases = melody.map((a, i) => orig[isLine ? i : at]?.pitch ?? Math.round(a.source_pitch))
  const pitchOffset = n.pitch - bases[isLine ? at : 0]
  const pitchMin = Math.min(-12, pitchOffset),
    pitchMax = Math.max(12, pitchOffset)
  const mixed = isLine && row.some((x) => x.role !== n.role)
  const singer = mixed ? '混合' : n.role
  const sourceOptions = candidates
    .map(
      (name, i) =>
        `<option value="${esc(name)}" ${name === n.sample ? 'selected' : ''}>录音 ${i + 1} · ${esc(library.personal.includes(n.role) ? n.role + '「' + n.word + '」' : name)}</option>`,
    )
    .join('')
  const palette = Object.keys(library.voices[n.role] || {})
    .map((c) => `<button data-char="${c}" class="${n.word === c ? 'active' : ''}">${c}</button>`)
    .join('')
  const preset = (library.presets[n.role] || [])
    .filter((s) => s !== titleOf(row))
    .sort((a, b) => Math.abs(a.length - row.length) - Math.abs(b.length - row.length))
    .slice(0, 4)
  const lyric = isLine
    ? `<div class="subheading">整句台词<span>${row.length} 字</span></div>
    <form id="editLine" class="textEdit"><input id="lineText" aria-label="整句台词" maxlength="24" value="${esc(titleOf(row))}"><button title="应用台词" type="submit">${icon('check')}</button></form>
    <div class="presets">${preset.map((s) => `<button data-preset="${s}">${s}</button>`).join('')}</div>
    <p class="notice">可自由组合：${[...new Set(Object.values(library.voices).flatMap((v) => Object.keys(v)))].join(' ')}</p>`
    : `<div class="subheading">替换「${esc(n.word)}」<span>第 ${line + 1} 句 · 第 ${at + 1} 字</span></div>
    <div class="charGrid">${palette}</div>
    <div class="samplePicker"><span>原声</span><select aria-label="选择原声" id="sampleName">${sourceOptions}</select><button data-do="sample" class="icon" title="播放这条原声">${icon('volume', 16)}</button></div>`
  const hint = disabled
    ? '<p class="notice">这句已锁定。<button data-do="unlock">解锁后继续编辑</button></p>'
    : ''
  const oldScroll = editor.scrollTop
  editor.innerHTML =
    hint +
    `<fieldset ${disabled ? 'disabled' : ''}>
    <div class="subheading">${isLine ? '整句声线' : '角色声线'}<button data-do="custom" class="addSound">${icon('plus', 14)}添加声音</button></div>
    <button class="picker" data-do="chooseVoice">${avatar(singer)}${singer}${icon('down', 16)}</button>
    ${lyric}<div class="rangeSet">
    ${isLine ? '' : slider('length', '字长', 80, Math.max(80, maxMs), 1, Math.round(n.length * 1000))}
    ${slider('pitch', '音高', pitchMin, pitchMax, 1, pitchOffset, '低', '高')}
    ${slider('tone', '音色', -5, 5, 0.1, n.tone, '厚实', '明亮')}
    ${slider('gain', '音量', 0, 200, 1, Math.round(n.gain * 100))}
    ${isLine ? '' : slider('start', '起音位置', Math.ceil(leftEdge * 1000), Math.max(Math.round(n.start * 1000), Math.floor((gapEnd - n.length) * 1000)), 1, Math.round(n.start * 1000))}
    </div></fieldset>`
  editor.scrollTop = oldScroll
  all('#controls input[type=range]').forEach(fillRange)
}
function description(key, value) {
  const v = Number(value)
  if (key === 'gain') return v + '%'
  if (key === 'length') return v + ' 毫秒'
  if (key === 'start') return (v / 1000).toFixed(3) + ' 秒'
  if (key === 'pitch')
    return v === 0 ? '原调' : v === 12 ? '高八度' : v === -12 ? '低八度' : (v > 0 ? '+' : '') + v + ' 半音'
  return v === 0 ? '原声' : (v > 0 ? '偏亮 ' : '偏厚 ') + Math.abs(v).toFixed(1)
}
function slider(field, name, min, max, step, value, left = '', right = '') {
  return `<div class="field"><div class="fieldTop"><label for="${field}">${name}</label><output for="${field}">${description(field, value)}</output></div>
    <div class="sliderLine"><input type="range" id="${field}" min="${min}" max="${max}" step="${step}" value="${value}" data-start="${value}"></div>
    ${left ? `<div class="rangeEnds"><span>${left}</span><span>${right}</span></div>` : ''}</div>`
}
async function change(op, fields = {}) {
  if (writing || loading || !project) return false
  writing = true
  player.pause()
  $('#saveState').innerHTML = icon('spin', 15) + '保存中'
  try {
    project = await api('change/' + project.id, { op, version: project.version, line: number(), ...fields })
    render()
    return true
  } catch (e) {
    $('#saveState').textContent = '本次未修改'
    toast(e.message)
    panel()
    return false
  } finally {
    writing = false
  }
}
function edit(set) {
  return change('edit', { items: [{ at, set }] })
}
function replace(text, role) {
  const chars = [...text.trim().replace(/\s/g, '')]
  const words = chars.map((word, i) => {
    const preferred = current()[i]
    const oldRole = role ?? (preferred?.word === word ? preferred.role : selected().role)
    return {
      word,
      role: library.voices[oldRole]?.[word]
        ? oldRole
        : Object.keys(library.voices).find((r) => library.voices[r][word]),
    }
  })
  const bad = words.find((w) => !w.role)
  if (bad) {
    toast('还没有「' + bad.word + '」的原声，请从已有字词中选择')
    return
  }
  return change('replace', { words })
}
function chooseVoice() {
  if (locked()) return
  const n = selected(),
    row = current(),
    isLine = mode === 'line'
  const choices = Object.entries(library.voices).map(([role, chars]) => {
    const viable = (isLine ? row : [n]).every((item) => chars[item.word])
    const presets = library.presets[role]
      .slice()
      .sort((a, b) => Math.abs(a.length - row.length) - Math.abs(b.length - row.length))
    const sequence = library.personal.includes(role)
      ? [...presets[0].repeat(row.length)].slice(0, row.length).join('')
      : presets[0]
    const text = viable ? (isLine ? titleOf(row) : n.word) : isLine ? sequence : Object.keys(chars)[0]
    const detail = viable ? '保留台词' : isLine ? '换成「' + text + '」' : '选择一个已有的字'
    return { role, text, detail, viable }
  })
  dialogs.open(
    'picker',
    isLine ? '整句换声线' : '选择声线和字',
    choices
      .map(
        (o) =>
          `<button class="option" data-role="${o.role}">${avatar(o.role)}<span>${o.role}<small>${o.detail}</small></span>${icon(o.role === n.role && o.viable ? 'check' : 'right', 17)}</button>`,
      )
      .join(''),
  )
  modal.querySelectorAll('[data-role]').forEach(
    (b, i) =>
      (b.onclick = () => {
        const { role, text, viable } = choices[i]
        if (!viable && !isLine) {
          dialogs.open(
            'picker',
            role + ' · 选择替换字',
            `<div class="charGrid">${Object.keys(library.voices[role])
              .map((w) => `<button data-pick="${w}">${w}</button>`)
              .join('')}</div>`,
          )
          modal.querySelectorAll('[data-pick]').forEach(
            (btn) =>
              (btn.onclick = () => {
                modal.close()
                edit({ word: btn.dataset.pick, role, pitch: adjustedPitch(n, role) })
              }),
          )
          return
        }
        modal.close()
        if (isLine) replace(text, role)
        else if (n.role !== role) edit({ role, word: text, pitch: adjustedPitch(n, role) })
      }),
  )
}
function adjustedPitch(n, role) {
  if (role === '大狗' && n.role !== '大狗' && n.pitch >= 60) return n.pitch - 12
  if (role !== '大狗' && n.role === '大狗' && n.pitch < 60) return n.pitch + 12
  return n.pitch
}
editor.addEventListener('input', (e) => {
  const el = e.target
  if (el.type !== 'range') return
  fillRange(el)
  el.closest('.field').querySelector('output').textContent = description(el.id, el.value)
})
editor.addEventListener('change', (e) => {
  const el = e.target,
    n = selected(),
    row = current()
  if (el.id === 'sampleName') return edit({ sample: el.value })
  if (el.type !== 'range') return
  const field = el.id,
    v = Number(el.value)
  if (v === Number(el.dataset.start)) return
  if (field === 'length') {
    const items = [{ at, set: { length: v / 1000 } }],
      next = row[at + 1]
    if (next && n.start + v / 1000 > next.start) {
      const start = +(n.start + v / 1000).toFixed(4)
      items.push({ at: at + 1, set: { start, length: +(next.start + next.length - start).toFixed(4) } })
    }
    return change('edit', { items })
  }
  const items = row.flatMap((item, i) => {
    if (mode === 'word' && i !== at) return []
    const value =
      field === 'start'
        ? v / 1000
        : field === 'gain'
          ? v / 100
          : field === 'pitch'
            ? item.pitch + v - Number(el.dataset.start)
            : v
    return [{ at: i, set: { [field]: value } }]
  })
  change('edit', { items })
})
editor.addEventListener('submit', (e) => {
  e.preventDefault()
  replace($('#lineText').value)
})
function sync(t, forced, inClip = false) {
  if (!project || !lines.length) return
  const playing = !$('#audio').paused
  const row = lines.findLastIndex((notes) => notes[0].start <= t + 0.06)
  const i = Math.max(0, row),
    j = Math.max(
      0,
      lines[i].findLastIndex((n) => n.start <= t + 0.03),
    )
  const word = lines[i][j]
  const active = playing && t >= word.start - 0.03 && t < word.start + word.length + 0.05
  const node = lyricList.children[i]?.querySelectorAll('.word')[j]
  const live = $('.word.live')
  if (live !== node || !active) {
    live?.classList.remove('live')
    $('.singing')?.classList.remove('singing')
    if (active) {
      node?.classList.add('live')
      lyricList.children[i]?.classList.add('singing')
    }
  }
  const follow = playing && $('#follow').checked && !inClip
  const inspecting =
    editor.contains(document.activeElement) ||
    modal.open ||
    (mobile() && document.body.classList.contains('editing'))
  if (!writing && ((forced && (line !== i || at !== j)) || (follow && active && i !== line && !inspecting))) {
    line = i
    at = j
    mark()
    panel()
  }
  if (((follow && active) || forced) && i !== viewBefore) {
    lyricList.children[i]?.scrollIntoView({ block: 'nearest', behavior: forced ? 'instant' : 'smooth' })
    viewBefore = i
  }
}
function showSetup(zip) {
  player.pause()
  setupView(library, init, zip)
}
function custom(file) {
  const inProject = project && !$('#desk').hidden
  const note = inProject && !locked() ? selected() : null
  addVoice(library.personal, note, file, async (item, apply) => {
    if (inProject) {
      await refreshLibrary()
      panel()
      if (apply && selected() === note) {
        mode = 'word'
        const { word, voice: role, sample } = item
        if (!(await edit({ word, role, sample, pitch: adjustedPitch(note, role) }))) return
      }
    } else await init()
    toast(
      '已保存「' +
        item.word +
        '」到 ' +
        item.voice +
        (item.hz ? '' : ' · 节奏播放') +
        (apply ? '，已替换选中字' : ''),
    )
  })
}
player.init(current, sync)
const actions = {
  sidebar() {
    if (document.body.classList.contains('editing') && mobile()) {
      actions.closeEditor()
      return
    }
    document.body.classList.toggle(matchMedia('(max-width:1130px)').matches ? 'expanded' : 'collapsed')
  },
  closeEditor() {
    document.body.classList.remove('editing')
  },
  import: () => (needsSetup(library) ? showSetup() : dialogs.importFile(init, library)),
  samples: () => dialogs.samples(library, custom, showSetup),
  custom: () => custom(),
  search() {
    songSearch.hidden = !songSearch.hidden
    if (songSearch.hidden) {
      songSearch.value = ''
      projects()
    } else songSearch.focus()
  },
  help: () => dialogs.help(),
  keys: () => dialogs.keys(),
  rename: () => dialogs.rename(project.name, (title) => change('rename', { title })),
  export: () => dialogs.export(project),
  play: () => player.toggle(),
  next: () => jump(Math.min(line + 1, lines.length - 1)),
  prev: () => jump(Math.max(line - 1, 0)),
  loop: () => player.loop(),
  mute: () => player.mute(),
  listen: () => player.listen(),
  draft: () => player.listen(true, original()),
  undo: () => change('undo'),
  redo: () => change('redo'),
  restore: () => change('restore'),
  unlock: () => change('lock'),
  chooseVoice,
  sample: () => sample(selected().sample),
}
songSearch.oninput = projects
document.addEventListener('click', (e) => {
  const el = e.target.closest('button,[data-do]')
  if (!el || el.disabled || el.closest('dialog')) return
  const d = el.dataset
  if (d.do) return actions[d.do]?.()
  if (d.song) return load(d.song)
  if (d.track) return player.switchTrack(d.track)
  if (d.mode) {
    mode = d.mode
    panel()
    editor.scrollTop = 0
    return
  }
  if (d.char && selected().word !== d.char) return edit({ word: d.char })
  if (d.preset) return replace(d.preset)
  const row = el.closest('[data-row]')
  if (!row || writing) return
  const i = Number(row.dataset.row)
  if ('word' in d) {
    mode = 'word'
    jump(i, Number(d.word), true)
    editor.scrollTop = 0
  } else if (d.rowAction === 'lock') {
    if (i !== line) jump(i)
    change('lock')
  } else if (d.rowAction === 'play') {
    jump(i)
    player.listen()
  } else {
    mode = 'line'
    jump(i, 0, true)
    editor.scrollTop = 0
    if (d.rowAction === 'voice') chooseVoice()
  }
})
document.addEventListener('keydown', (e) => {
  if (modal.open || e.target.closest('input,select,textarea')) return
  const key = e.key.toLowerCase()
  if ((e.ctrlKey || e.metaKey) && key === 'o') {
    e.preventDefault()
    actions.import()
    return
  }
  if (key === 'escape') document.body.classList.remove('expanded', 'editing')
  if (!project || writing) return
  if ((e.ctrlKey || e.metaKey) && key === 'z') {
    e.preventDefault()
    if (e.shiftKey ? project.redo : project.undo) change(e.shiftKey ? 'redo' : 'undo')
  } else if (e.code === 'Space') {
    e.preventDefault()
    player.toggle()
  } else if (key === 'arrowdown' || key === 'arrowup') {
    e.preventDefault()
    jump(line + (key === 'arrowdown' ? 1 : -1))
  } else if (['arrowleft', 'arrowright'].includes(key) && e.target !== $('#waveform')) {
    e.preventDefault()
    jump(line, clamp(at + (key === 'arrowright' ? 1 : -1), 0, current().length - 1))
  } else if (key === 'l' && !e.metaKey && !e.ctrlKey) player.loop()
})
window.addEventListener('dragover', (e) => {
  if (!e.dataTransfer.types.includes('Files')) return
  e.preventDefault()
  if (!modal.open) {
    $('#dropOverlay').textContent = !library?.setup.bank ? '拖入音源 ZIP 或音频文件' : '松开以导入歌曲'
    $('#dropOverlay').hidden = false
  }
})
window.addEventListener('dragleave', (e) => {
  if (!e.relatedTarget) $('#dropOverlay').hidden = true
})
window.addEventListener('drop', (e) => {
  e.preventDefault()
  $('#dropOverlay').hidden = true
  const file = e.dataTransfer.files[0]
  if (!file || !library || (modal.open && !['import', 'bank'].includes(modal.dataset.type))) return
  if (/\.zip$/i.test(file.name)) {
    if (library.setup.bank) return toast('经典音源包已安装，可在音源库试听')
    modal.close()
    return showSetup(file)
  }
  if ((modal.open && modal.dataset.type === 'bank') || !$('#resources').hidden) return custom(file)
  if (needsSetup(library)) return showSetup()
  dialogs.importFile(init, library, file)
})
init()
