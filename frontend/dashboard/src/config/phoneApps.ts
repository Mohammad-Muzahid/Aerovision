// Free Android apps that turn a phone into a Wi-Fi camera, and the address each one streams MJPEG on.
export const PHONE_APPS = {
  ipwebcam: { label: 'IP Webcam', port: 8080, path: '/video', hint: 'In the app, scroll down and tap “Start server”. Use the IP it shows (http, port 8080); the dashboard uses plain http because the app’s https certificate cannot be verified.' },
  droidcam: { label: 'DroidCam', port: 4747, path: '/video', hint: 'Open the app; it shows the Wi-Fi IP and port.' },
  custom: { label: 'Other app (full address)', port: 0, path: '', hint: 'Paste the http:// or rtsp:// address the app shows.' },
} as const
export type PhoneApp = keyof typeof PHONE_APPS

const IPV4 = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/

export function phoneUrl(app: PhoneApp, ip: string, custom: string): string | null {
  if (app === 'custom') return /^(https?|rtsps?):\/\/\S+$/.test(custom.trim()) ? custom.trim() : null
  const m = IPV4.exec(ip.trim())
  if (!m || m.slice(1).some((n) => Number(n) > 255)) return null
  const { port, path } = PHONE_APPS[app]
  return `http://${ip.trim()}:${port}${path}`
}
