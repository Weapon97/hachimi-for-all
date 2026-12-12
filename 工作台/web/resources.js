import { $, all, events, toast } from './shared.js'

let busy = false

export function needsSetup(library) {
  const { bank, game, demucs, ffmpeg } = library.setup
  return !((bank || library.personal.length) && game && demucs && ffmpeg)
}

export function setupView(library, refresh, zip) {
  const { bank, game, demucs, ffmpeg } = library.setup
  const mb = (game ? 0 : 187) + (demucs ? 0 : 319)
  const models = $('#getModels')
  const bar = $('#installProgress')
  const status = $('#modelState')
  const message = $('#setupError')
  $('#resources').hidden = false
  $('#desk').hidden = $('#empty').hidden = true
  document.body.classList.remove('expanded', 'editing')
  if (busy) return

  models.hidden = !mb
  status.textContent = mb ? '约 ' + mb + ' MB' : '已就绪'
  $('#bankState').textContent = library.count ? library.count + ' 条录音' : '待导入'
  $('#bankButtons').hidden = $('#bankHint').hidden = bank
  $('#yourVoice').hidden = bank || library.personal.length > 0
  $('#hearBank').hidden = !library.count
  $('#noFFmpeg').hidden = ffmpeg
  message.textContent = ''
  models.onclick = () => run(download)
  $('#chooseZip').onclick = () => $('#bankZip').click()
  $('#chooseFolder').onclick = () => $('#bankFolder').click()
  $('#bankZip').onchange = (event) => run(() => upload(event.target.files, true))
  $('#bankFolder').onchange = (event) => run(() => upload(event.target.files, false))
  if (zip) run(() => upload([zip], true))

  async function run(task) {
    if (busy) return
    busy = true
    all('#resources button').forEach((button) => (button.disabled = true))
    let failure
    try {
      await task()
    } catch (e) {
      failure = e.message
    } finally {
      busy = false
      bar.hidden = true
      all('#resources button').forEach((button) => (button.disabled = false))
      $('#bankZip').value = $('#bankFolder').value = ''
    }
    if (failure) {
      setupView(library, refresh)
      message.textContent = failure
    } else await refresh()
  }

  async function download() {
    bar.hidden = false
    bar.removeAttribute('value')
    status.textContent = '正在连接…'
    const r = await fetch('/api/setup/models', { method: 'POST', headers: { 'X-Studio': '1' } })
    let stage, ready
    for await (const event of events(r)) {
      if (event.stage) {
        stage = event.stage
        status.textContent = stage
        bar.removeAttribute('value')
      }
      if (event.done) {
        status.textContent = stage + ' · ' + Math.round(event.done / 1048576) + ' MB'
        if (event.total) {
          bar.max = event.total
          bar.value = event.done
        }
      }
      if (event.ready) ready = true
    }
    if (!ready) throw new Error('下载中断，请重试')
    toast('改唱模型已就绪')
  }

  async function upload(files, zip) {
    const data = new FormData()
    let size = 0
    for (const file of files) {
      if (!zip && !/^(oto\.ini|.+\.(wav|frq))$/.test(file.name)) continue
      size += file.size
      data.append(zip ? 'zip' : 'bank', file, file.webkitRelativePath || file.name)
    }
    if (size > 100 * 1024 * 1024) throw new Error('请只选择 ha ji mi 音源包，最大 100 MB')
    $('#bankState').textContent = '正在检查录音和音高…'
    const r = await fetch('/api/setup/bank', { method: 'POST', headers: { 'X-Studio': '1' }, body: data })
    const result = await r.json()
    if (!r.ok) throw new Error(result.error)
    toast('已导入 ' + result.count + ' 条录音')
  }
}
