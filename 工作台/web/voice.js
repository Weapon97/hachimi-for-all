import { $, icon, esc, clamp } from './shared.js'
import { dialogs } from './dialogs.js'

const rate = 44100
const modal = $('#modal')

async function postVoice(path, body, signal) {
  const r = await fetch('/api/voice/' + path, { method: 'POST', body, signal, headers: { 'X-Studio': '1' } })
  if (!r.ok) throw new Error((await r.json()).error)
  return r
}

// 取每列峰值，拖动时只重绘选区，不反复扫描整段录音。
function waveform(canvas, samples) {
  const g = canvas.getContext('2d')
  const { width, height } = canvas
  const peaks = new Float32Array(width / 4)
  for (let i = 0; i < samples.length; i++) {
    const bar = Math.floor((i * peaks.length) / samples.length)
    peaks[bar] = Math.max(peaks[bar], Math.abs(samples[i]))
  }
  const scale = (height - 28) / Math.max(...peaks, 0.001)
  return (left, right) => {
    const a = left * width,
      b = right * width
    g.clearRect(0, 0, width, height)
    g.fillStyle = '#ff88561f'
    g.fillRect(a, 0, b - a, height)
    peaks.forEach((peak, i) => {
      const x = 4 * i,
        h = Math.max(2, peak * scale)
      g.fillStyle = x >= a && x < b ? '#ff9b71' : '#777'
      g.fillRect(x, (height - h) / 2, 2.6, h)
    })
    for (const x of [a, b]) {
      g.fillStyle = '#ff8856'
      g.fillRect(clamp(x - 2, 0, width - 4), 0, 4, height)
      g.beginPath()
      g.roundRect(clamp(x - 8, 0, width - 16), height / 2 - 19, 16, 38, 6)
      g.fill()
      g.fillStyle = '#49210e'
      g.fillRect(clamp(x - 1, 7, width - 9), height / 2 - 9, 2, 18)
    }
  }
}

export function addVoice(roles, note, initial, saved) {
  $('#sampleAudio').pause()
  const preferred = roles.includes(note?.role) ? note.role : roles[0] || '我的声音'
  dialogs.open(
    'voice',
    '添加声音',
    `
    <input id="voiceFile" type="file" accept=".mp3,.wav,.m4a,.flac,.aac" hidden>
    <button id="drop">${icon('upload', 26)}选择录音或拖到这里<small>MP3、WAV、M4A、FLAC · 最长 3 分钟，30 MB</small></button>
    <p id="voiceIntro">选一段干净的录音，截取一个字或一次叫声。保存后就能用它改唱，不需要音源包。</p>
    <div id="voiceClip" hidden>
      <div class="fileRow">${icon('wave')}<b id="voiceName"></b><button id="voiceAgain">换一段</button></div>
      <canvas id="voiceWave" width="1000" height="196" aria-label="拖动选区两端截取声音，也可以输入下方的起止秒数"></canvas>
      <div class="timeHint"><span>拖动两端，选取 0.1 至 3 秒</span><button id="zoomVoice" hidden>放大选区</button><output id="voiceDuration"></output></div>
      <div class="formline voiceTimes">
        <label>起点（秒）<input id="voiceStart" type="number" min="0" step="0.001"></label>
        <label>终点（秒）<input id="voiceEnd" type="number" min="0" step="0.001"></label>
      </div>
      <div class="voiceActions">
        <button id="hearRaw">${icon('play', 15)}听原声</button>
        <button id="hearTune">${icon('note', 16)}试唱三音</button>
      </div>
      <p id="voiceResult" aria-live="polite">试唱会自动找音高和适合拉长的部分。</p>
      <div class="formline voiceNames">
        <label>角色名<input id="voiceRole" class="valueInput" maxlength="8" list="voiceRoles" value="${esc(preferred)}" placeholder="例如：小柴"></label>
        <datalist id="voiceRoles">${roles.map((r) => `<option value="${esc(r)}"></option>`).join('')}</datalist>
        <label>对应的字<input id="voiceWord" class="valueInput" placeholder="例如：汪" autocomplete="off"></label>
      </div>
      <div class="voiceActions">
        <button id="saveVoice" class="${note ? '' : 'primary'}">保存到音源库</button>
        ${note ? `<button id="applyVoice" class="primary">保存并替换「${esc(note.word)}」</button>` : ''}
      </div>
    </div>`,
  )
  const input = $('#voiceFile'),
    canvas = $('#voiceWave'),
    start = $('#voiceStart'),
    end = $('#voiceEnd')
  const hint = $('#voiceResult'),
    message = $('.modalError'),
    intro = $('#voiceIntro')
  const abort = new AbortController()
  let samples,
    draw,
    ms,
    left = 0,
    width,
    audio,
    playing,
    drag,
    busy = false,
    audition
  modal.addEventListener(
    'close',
    () => {
      abort.abort()
      audio?.close()
    },
    { once: true },
  )
  const decode = async (r) => new OfflineAudioContext(1, 1, rate).decodeAudioData(await r.arrayBuffer())
  const pos = (e) => {
    const box = canvas.getBoundingClientRect()
    return left + Math.round(width * clamp((e.clientX - box.left) / box.width, 0, 1))
  }
  const bounds = () => [start, end].map((el) => Math.round(el.valueAsNumber * 1000))
  const valid = (a, b) => a >= 0 && b <= ms && b - a >= 100 && b - a <= 3000
  function selection(a, b) {
    start.value = (a / 1000).toFixed(3)
    end.value = (b / 1000).toFixed(3)
    update()
  }
  function update() {
    const [a, b] = bounds()
    playing?.stop()
    audition = null
    hint.textContent = '试唱会自动找音高和适合拉长的部分。'
    message.textContent = ''
    const ok = valid(a, b)
    $('#voiceDuration').textContent = ok ? ((b - a) / 1000).toFixed(3) + ' 秒' : '请调整选区'
    if (width < ms && (a < left || b > left + width)) zoom(false)
    if (Number.isFinite(a + b)) draw(clamp((a - left) / width, 0, 1), clamp((b - left) / width, 0, 1))
  }
  function zoom(detail) {
    const [a, b] = bounds()
    width = detail && valid(a, b) ? Math.min(ms, Math.max(1200, 2 * (b - a))) : ms
    left = width === ms ? 0 : clamp(Math.round((a + b - width) / 2), 0, ms - width)
    draw = waveform(
      canvas,
      samples.subarray(Math.round((left * rate) / 1000), Math.round(((left + width) * rate) / 1000)),
    )
    $('#zoomVoice').textContent = width === ms ? '放大选区' : '看全段'
  }
  $('#zoomVoice').onclick = () => {
    zoom(width === ms)
    update()
  }
  function slice() {
    const [a, b] = bounds()
    if (!valid(a, b)) throw new Error('请在录音范围内选取 0.1 至 3 秒')
    return samples.slice(Math.round((a * rate) / 1000), Math.round((b * rate) / 1000))
  }
  async function run(task) {
    if (busy) return
    busy = true
    message.textContent = ''
    const controls = modal.querySelectorAll('input,button:not([data-dismiss])')
    controls.forEach((el) => (el.disabled = true))
    try {
      await task()
    } catch (e) {
      if (!abort.signal.aborted) message.textContent = e.message
    } finally {
      busy = false
      controls.forEach((el) => (el.disabled = false))
    }
  }
  function select(file) {
    if (!file) return
    run(async () => {
      if (file.size > 30 * 1024 * 1024) throw new Error('请选择 30 MB 以内的录音')
      playing?.stop()
      const text = intro.textContent
      intro.textContent = '正在读取录音…'
      try {
        const buffer = await decode(await postVoice('decode', file, abort.signal))
        if (abort.signal.aborted) return
        samples = buffer.getChannelData(0)
        ms = Math.floor((samples.length * 1000) / rate)
        start.max = end.max = ms / 1000
        $('#zoomVoice').hidden = ms <= 3000
        zoom(false)
        $('#drop').hidden = intro.hidden = true
        $('#voiceClip').hidden = false
        $('#voiceName').textContent = file.name
        selection(0, Math.min(ms, ms <= 3000 ? ms : 1000))
      } finally {
        intro.textContent = text
        input.value = ''
      }
    })
  }
  $('#drop').onclick = $('#voiceAgain').onclick = () => input.click()
  input.onchange = () => select(input.files[0])
  modal.addEventListener('drop', (e) => select(e.dataTransfer.files[0]), { signal: abort.signal })
  start.oninput = end.oninput = update
  canvas.onpointerdown = (e) => {
    if (busy) return
    const [a, b] = bounds(),
      t = pos(e)
    const edge = Math.min((b - a) / 3, (16 * width) / canvas.clientWidth)
    const handle = valid(a, b) && t > a + edge && t < b - edge ? 'move' : t < (a + b) / 2 ? 'start' : 'end'
    if (valid(a, b) && (t < a - edge || t > b + edge)) {
      const begin = clamp(t - Math.round((b - a) / 2), left, left + width - (b - a))
      drag = { a: begin, b: begin + (b - a), t, handle: 'move' }
    } else drag = { a, b, t, handle }
    canvas.setPointerCapture(e.pointerId)
    canvas.onpointermove(e)
  }
  canvas.onpointermove = (e) => {
    if (!drag || busy) return
    const { a, b, t, handle } = drag,
      v = pos(e)
    if (!valid(a, b)) {
      const left = Math.min(v, ms - 100)
      selection(left, Math.min(ms, left + 1000))
    } else if (handle === 'move') {
      const offset = clamp(v - t, -a, ms - b)
      selection(a + offset, b + offset)
    } else if (handle === 'start') selection(clamp(v, Math.max(0, b - 3000), b - 100), b)
    else selection(a, clamp(v, a + 100, Math.min(ms, a + 3000)))
  }
  canvas.onlostpointercapture = () => {
    drag = null
  }
  function play(tuned) {
    run(async () => {
      const clip = slice()
      playing?.stop()
      audio ??= new AudioContext()
      await audio.resume()
      let buffer
      if (tuned) {
        if (!audition) {
          const r = await postVoice('preview', clip, abort.signal)
          const hz = Number(r.headers.get('X-Voice-Hz'))
          audition = await decode(r)
          hint.textContent = hz
            ? '音高约 ' + Math.round(hz) + ' Hz · 将跟随歌曲旋律演唱'
            : '没有稳定音高，将按节奏播放，适合叫声或打击声。'
        }
        buffer = audition
      } else {
        buffer = audio.createBuffer(1, clip.length, rate)
        buffer.copyToChannel(clip, 0)
      }
      if (abort.signal.aborted) return
      playing = audio.createBufferSource()
      playing.buffer = buffer
      playing.connect(audio.destination)
      playing.start()
    })
  }
  $('#hearRaw').onclick = () => play(false)
  $('#hearTune').onclick = () => play(true)
  function save(apply) {
    run(async () => {
      const role = $('#voiceRole').value.trim(),
        word = $('#voiceWord').value.trim()
      if (!role || [...word].length !== 1) throw new Error('请填写角色名和一个对应的字，例如「汪」')
      const query = new URLSearchParams({ role, word })
      const r = await postVoice('save?' + query, slice(), abort.signal)
      const item = await r.json()
      modal.close()
      await saved(item, apply)
    })
  }
  $('#saveVoice').onclick = () => save(false)
  if (note) $('#applyVoice').onclick = () => save(true)
  if (initial) select(initial)
}
