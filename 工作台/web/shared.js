import { icon } from './icons.js'
export { icon }
export const $ = (selector) => document.querySelector(selector)
export const all = (selector) => [...document.querySelectorAll(selector)]
export const esc = (value) =>
  String(value).replace(
    /[&<>"']/g,
    (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch],
  )
export const cover = (id) => (['fire', 'poker'].includes(id) ? id + '.svg' : 'vinyl.svg')
const portraits = new Map([
  ['哈基米', 'cat'],
  ['叮咚鸡', 'chick'],
  ['大狗', 'dog'],
  ['混合', 'tag'],
  ['拼字', 'tag'],
])
export const avatar = (role) =>
  portraits.has(role)
    ? '<img class="avatar" src="/' + portraits.get(role) + '.svg" alt="">'
    : '<span class="avatar initial" aria-hidden="true">' + esc([...role][0]) + '</span>'
export const clock = (t) =>
  [Math.floor(t / 60), Math.floor(t % 60)].map((n) => String(n).padStart(2, '0')).join(':')
export const clamp = (v, min, max) => Math.min(max, Math.max(min, v))
export function fillRange(el) {
  const span = el.max - el.min
  el.disabled = span <= 0
  el.style.setProperty('--value', (span > 0 ? (100 * (el.value - el.min)) / span : 0) + '%')
}
let until
export function toast(msg) {
  clearTimeout(until)
  $('#toast').textContent = msg
  $('#toast').hidden = false
  until = setTimeout(() => ($('#toast').hidden = true), 3200)
}
export async function api(path, body) {
  const r = await fetch(
    '/api/' + path,
    body
      ? {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-Studio': '1' },
          body: JSON.stringify(body),
        }
      : {},
  )
  const result = await r.json()
  if (!r.ok) throw new Error(result.error || '请求失败，请重试')
  return result
}
export async function* events(response) {
  if (!response.ok) throw new Error((await response.json()).error)
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let rest = ''
  while (true) {
    const chunk = await reader.read()
    if (chunk.done) break
    const lines = (rest + chunk.value).split('\n')
    rest = lines.pop()
    for (const line of lines) {
      const event = JSON.parse(line)
      if (event.error) throw new Error(event.error)
      yield event
    }
  }
}
export function media(p, track) {
  return '/audio/' + p.id + '/' + track + '?v=' + p.version
}
export function sample(name) {
  const a = $('#sampleAudio')
  $('#audio').pause()
  a.src = '/sample/' + encodeURIComponent(name)
  a.play().catch(() => toast('这条采样暂时无法播放'))
}
