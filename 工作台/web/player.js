import { $, all, icon, clamp, clock, fillRange, toast, media } from './shared.js'
const audio = $('#audio')
const canvas = $('#waveform')
const play = $('#play')
let project,
  mode = 'mix',
  loop = false,
  clip = null,
  position = 0,
  drag = false,
  frame
let currentLine,
  onTick,
  pendingPosition = null,
  busy = false
function showPlay() {
  play.innerHTML = icon(busy ? 'spin' : audio.paused ? 'play' : 'pause', 22)
  play.title = audio.paused ? '播放 (空格)' : '暂停 (空格)'
  document.body.classList.toggle('playing', !audio.paused)
  $('#listen').innerHTML =
    icon(clip && !audio.paused && mode !== 'draft' ? 'pause' : 'play') +
    (clip && !audio.paused && mode !== 'draft' ? '暂停试听' : '试听本句')
  $('#draft').classList.toggle('active', mode === 'draft' && !audio.paused)
}
function draw() {
  if (!project) return
  const w = canvas.clientWidth,
    h = canvas.clientHeight
  if (!w || !h) return
  const dpr = window.devicePixelRatio || 1
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr)
    canvas.height = Math.round(h * dpr)
  }
  const ctx = canvas.getContext('2d')
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, w, h)
  const amount = Math.floor(w / 3.6),
    heights = project.wave,
    cursor = (position / project.duration) * w
  for (let i = 0; i < amount; i++) {
    const x = ((i + 0.5) * w) / amount
    const index = Math.floor((i / amount) * heights.length)
    const amp = heights[index]
    const height = Math.max(3, Math.round((h - 12) * amp ** 1.55))
    ctx.fillStyle = x < cursor ? '#f5f5f5' : '#818181'
    ctx.beginPath()
    ctx.roundRect(x - 1.12, (h - height) / 2, 2.24, height, 1.12)
    ctx.fill()
  }
  const x = clamp(cursor, 2, w - 2)
  ctx.fillStyle = '#ff925d'
  ctx.fillRect(x - 1, 4, 2, h - 5)
  ctx.beginPath()
  ctx.arc(x, 4, 3.4, 0, 2 * Math.PI)
  ctx.fill()
  $('#elapsed').textContent = clock(position)
  canvas.setAttribute('aria-valuenow', position.toFixed(1))
  canvas.setAttribute('aria-valuetext', clock(position))
}
function seek(t, notify = true) {
  if (!project) return
  position = clamp(t, 0, project.duration)
  if (audio.readyState >= 1) {
    audio.currentTime = position
    pendingPosition = null
  } else pendingPosition = position
  if (notify) onTick(position, true)
  draw()
}
function changeTrack(track, t) {
  mode = track
  all('[data-track]').forEach((b) => b.classList.toggle('on', b.dataset.track === track))
  const url = media(project, mode)
  if (audio.getAttribute('src') !== url) {
    audio.pause()
    audio.src = url
    pendingPosition = t
    audio.load()
  }
  seek(t, false)
}
function bounds(line) {
  return {
    start: Math.max(0, line[0].start - 0.135),
    end: Math.min(project.duration, line.at(-1).start + line.at(-1).length + 0.035),
  }
}
function run() {
  $('#sampleAudio').pause()
  if (audio.readyState < 3) {
    busy = true
    showPlay()
  }
  audio.play().catch((e) => {
    if (e.name !== 'AbortError') {
      busy = false
      showPlay()
      toast('无法播放，请检查音频文件')
    }
  })
}
function tick() {
  if (!project || drag || audio.paused) return
  position = audio.currentTime
  if (clip && position >= clip.end) {
    if (loop) {
      seek(clip.start, false)
    } else {
      const t = clip.start
      audio.pause()
      clip = null
      if (mode === 'draft') changeTrack('mix', t)
      else seek(t, false)
      onTick(t, false)
      return
    }
  }
  draw()
  onTick(position, false, !!clip)
  frame = requestAnimationFrame(tick)
}
function pause() {
  audio.pause()
  busy = false
  showPlay()
}
function stopClip() {
  clip = null
  if (mode === 'draft') changeTrack('mix', position)
}
export const player = {
  init(getLine, callback) {
    currentLine = getLine
    onTick = callback
    audio.volume = 0.8
    fillRange($('#volume'))
    audio.onloadedmetadata = () => {
      if (pendingPosition !== null) seek(pendingPosition, false)
    }
    audio.onplaying = () => {
      cancelAnimationFrame(frame)
      busy = false
      showPlay()
      tick()
    }
    audio.onpause = () => {
      cancelAnimationFrame(frame)
      busy = false
      showPlay()
      onTick(position, false, !!clip)
    }
    audio.onended = () => {
      if (loop && clip) {
        seek(clip.start, false)
        run()
      } else {
        stopClip()
        seek(0, true)
        showPlay()
      }
    }
    audio.onerror = () => {
      busy = false
      showPlay()
      if (audio.getAttribute('src')) toast('无法读取音轨，请刷新工程或检查音源')
    }
    $('#volume').oninput = (e) => {
      audio.volume = Number(e.target.value) / 100
      audio.muted = false
      fillRange(e.target)
      this.volumeIcon()
    }
    new ResizeObserver(draw).observe(canvas)
    const ratio = (e) => clamp((e.clientX - canvas.getBoundingClientRect().left) / canvas.clientWidth, 0, 1)
    canvas.onpointerdown = (e) => {
      if (!project) return
      drag = true
      canvas.setPointerCapture(e.pointerId)
      stopClip()
      seek(ratio(e) * project.duration)
    }
    canvas.onpointermove = (e) => {
      if (!project) return
      const time = ratio(e) * project.duration
      $('#hoverTime').hidden = false
      $('#hoverTime').textContent = clock(time)
      $('#hoverTime').style.left = clamp(ratio(e) * 100, 3, 97) + '%'
      if (drag) seek(time)
    }
    canvas.onlostpointercapture = () => {
      drag = false
      if (loop) clip = bounds(currentLine())
      cancelAnimationFrame(frame)
      if (!audio.paused) tick()
    }
    canvas.onpointerleave = () => ($('#hoverTime').hidden = true)
    canvas.onkeydown = (e) => {
      if (!['ArrowRight', 'ArrowLeft'].includes(e.key)) return
      e.preventDefault()
      stopClip()
      seek(position + (e.key === 'ArrowRight' ? 1 : -1))
    }
  },
  load(p, reset) {
    pause()
    project = p
    clip = null
    if (reset) {
      loop = false
      this.loopIcon()
    }
    const selected = reset || mode === 'draft' ? 'mix' : mode
    canvas.setAttribute('aria-valuemax', p.duration)
    $('#duration').textContent = clock(p.duration)
    changeTrack(selected, reset ? 0 : position)
    draw()
  },
  pause,
  seekTo(t) {
    stopClip()
    seek(t, false)
    if (loop) clip = bounds(currentLine())
  },
  switchTrack(track) {
    const keep = !audio.paused
    changeTrack(track, position)
    if (keep) run()
  },
  toggle() {
    if (!audio.paused || busy) {
      pause()
      if (!loop) stopClip()
      return
    }
    if (!clip && loop) clip = bounds(currentLine())
    if (clip && (position >= clip.end || position < clip.start)) seek(clip.start, false)
    run()
  },
  listen(draft = false, notes = currentLine()) {
    if (clip && !audio.paused && draft === (mode === 'draft')) {
      pause()
      stopClip()
      return
    }
    clip = bounds(notes)
    changeTrack(draft ? 'draft' : 'mix', clip.start)
    run()
  },
  loopIcon() {
    $('#loop').classList.toggle('active', loop)
    $('#loop').setAttribute('aria-pressed', String(loop))
  },
  loop() {
    loop = !loop
    clip = loop ? bounds(currentLine()) : null
    if (loop && (position < clip.start || position >= clip.end)) seek(clip.start, false)
    this.loopIcon()
    toast(loop ? '循环播放选中句' : '已关闭循环')
  },
  mute() {
    audio.muted = !audio.muted
    this.volumeIcon()
  },
  volumeIcon() {
    $('#mute').innerHTML = icon(audio.muted || !audio.volume ? 'mute' : 'volume')
  },
}
