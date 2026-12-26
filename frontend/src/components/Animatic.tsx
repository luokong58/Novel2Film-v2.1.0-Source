import { useEffect, useRef, useState } from 'react'
type Frame = Record<string, string | number | string[]>
function paint(
  canvas: HTMLCanvasElement,
  item: Frame,
  index: number,
  t: number,
) {
  const c = canvas.getContext('2d')!
  const words = String(item.visual)
  const night = /夜|暗|灯|雨/.test(words)
  const coast = /海|岛|灯塔|码头|船|潮/.test(words)
  const sky = c.createLinearGradient(0, 0, 0, 540)
  sky.addColorStop(0, night ? '#101733' : '#344762')
  sky.addColorStop(0.75, night ? '#587a8a' : '#ffb472')
  sky.addColorStop(1, '#23293b')
  c.fillStyle = sky
  c.fillRect(0, 0, 960, 540)
  c.save()
  c.translate(480, 270)
  const zoom =
    (item.framing === '近景' ? 1.32 : item.framing === '中景' ? 1.14 : 1) +
    (item.movement === '固定' ? 0 : t * 0.09)
  c.scale(zoom, zoom)
  c.translate(-480, -270)
  const sun = 220 + ((index * 237) % 520)
  c.fillStyle = night ? '#cddaea' : '#ffd79e'
  c.beginPath()
  c.arc(sun, 140, 48, 0, Math.PI * 2)
  c.fill()
  for (let layer = 1; layer <= 3; layer++) {
    c.fillStyle = ['', '#465469', '#303f54', '#1b2b40'][layer]
    c.beginPath()
    c.moveTo(0, 540)
    for (let x = 0; x <= 980; x += 5)
      c.lineTo(
        x,
        188 +
          layer * 36 +
          Math.sin(x / 80 + layer * 4 + index) * 23 +
          Math.cos(x / 39) * 14,
      )
    c.lineTo(980, 540)
    c.fill()
  }
  if (coast) {
    c.fillStyle = '#244459'
    c.fillRect(0, 305, 960, 240)
    for (let i = 0; i < 95; i++) {
      c.fillStyle = i % 4 ? '#7298a677' : '#e7c59088'
      c.fillRect(
        (i * 131 + t * 60) % 960,
        311 + ((i * 33) % 199),
        9 + 22 * Math.sin(i + t * 3),
        2,
      )
    }
  }
  const x = index % 2 ? 320 : 654
  c.fillStyle = '#111d2b'
  if (words.includes('灯塔')) {
    c.beginPath()
    c.moveTo(x - 32, 329)
    c.lineTo(x - 15, 130)
    c.lineTo(x + 15, 130)
    c.lineTo(x + 32, 329)
    c.fill()
    c.fillRect(x - 22, 116, 44, 22)
    c.fillStyle = '#ffd593'
    c.fillRect(x - 14, 120, 28, 10)
    c.fillStyle = '#ffda9638'
    c.beginPath()
    c.moveTo(x, 125)
    c.lineTo(0, 95 + t * 35)
    c.lineTo(0, 155 + t * 35)
    c.fill()
  } else {
    c.fillRect(x - 6, 262, 12, 50)
    c.beginPath()
    c.arc(x, 253, 10, 0, Math.PI * 2)
    c.fill()
    c.fillRect(x - 5, 307, 4, 25)
    c.fillRect(x + 2, 307, 4, 25)
  }
  c.restore()
  c.fillStyle = '#0c1019e6'
  c.fillRect(0, 388, 960, 152)
  c.font = 'bold 20px sans-serif'
  c.fillStyle = '#ffc382'
  c.fillText(
    [
      item.shot,
      item.framing,
      item.angle,
      item.movement,
      item.seconds + 's',
    ].join('   /   '),
    36,
    427,
    885,
  )
  c.fillStyle = 'white'
  c.font = '23px sans-serif'
  c.fillText(words.replaceAll('\n', ' ').slice(0, 42), 36, 468, 880)
  c.font = '18px sans-serif'
  c.fillStyle = '#ced9df'
  c.fillText('声音 · ' + item.sound, 36, 508, 885)
  c.fillText('MOCK  /  预演', 36, 40)
}
function save(blob: Blob, name: string) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 3000)
}
export function Animatic({
  shots,
  lock,
}: {
  shots: Frame[]
  lock: (on: boolean) => void
}) {
  const ref = useRef<HTMLCanvasElement>(null)
  const [index, pick] = useState(0),
    [record, set] = useState(false),
    [error, fail] = useState('')
  const selected = Math.min(index, shots.length - 1)
  const stop = useRef(false)
  useEffect(() => {
    paint(ref.current!, shots[selected], selected, 0)
    return () => {
      stop.current = true
    }
  }, [selected, shots])
  async function film() {
    const canvas = ref.current!
    let stream: MediaStream | undefined
    set(true)
    lock(true)
    stop.current = false
    fail('')
    try {
      stream = canvas.captureStream(24)
      const recorder = new MediaRecorder(stream, { mimeType: 'video/webm' })
      const pieces: Blob[] = []
      const result = new Promise<Blob>((resolve, reject) => {
        recorder.ondataavailable = (e) => pieces.push(e.data)
        recorder.onstop = () =>
          resolve(new Blob(pieces, { type: 'video/webm' }))
        recorder.onerror = reject
      })
      recorder.start()
      for (const [i, shot] of shots.entries()) {
        const start = performance.now(),
          duration = Number(shot.seconds) * 1000
        while (!stop.current && performance.now() - start < duration) {
          paint(canvas, shot, i, (performance.now() - start) / duration)
          await new Promise((r) => setTimeout(r, 40))
        }
        if (stop.current) break
      }
      recorder.stop()
      const blob = await result
      if (!blob.size) throw Error()
      if (!stop.current) save(blob, 'Novel2Film-Mock.webm')
    } catch {
      fail('录制失败，请使用支持 WebM 录制的 Chromium。')
    } finally {
      stream?.getTracks().forEach((track) => track.stop())
      set(false)
      lock(false)
      paint(canvas, shots[selected], selected, 0)
    }
  }
  return (
    <div className="take">
      <small>
        Mock 图像与视频 · 本地示意构图，无音轨。录制时请保持页面可见。
      </small>
      <canvas
        ref={ref}
        width={960}
        height={540}
        className="w-full rounded-lg my-3"
      />
      <select
        aria-label="预演镜头"
        disabled={record}
        value={selected}
        onChange={(e) => pick(Number(e.target.value))}
      >
        {shots.map((s, i) => (
          <option key={i} value={i}>
            {s.shot} · {s.location}
          </option>
        ))}
      </select>
      <button
        disabled={record}
        onClick={() =>
          ref.current?.toBlob(
            (b) => b && save(b, 'Mock-' + (selected + 1) + '.png'),
          )
        }
      >
        保存关键帧 PNG
      </button>
      {record ? (
        <button
          onClick={() => {
            stop.current = true
          }}
        >
          取消录制
        </button>
      ) : (
        <button onClick={film}>
          录制全部 WebM · {shots.reduce((s, x) => s + Number(x.seconds), 0)} 秒
        </button>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  )
}
