/**
 * Mock POST /kb/suggest (docs/ai-api.md): a keyword match over a few public KB articles, with
 * short answers taken from their Fix sections in kb/guides. The real API searches by vector
 * similarity and writes the answer with an LLM.
 */

import type { AISource, SelfServiceAnswer } from '../api/types'

interface Article {
  keywords: string[]
  source: Omit<AISource, 'score'>
  answer: string
}

const ARTICLES: Article[] = [
  {
    keywords: ['vpn', 'globalprotect'],
    source: { doc_id: 'KB-0001', title: 'VPN not connecting', section: 'Fix' },
    answer:
      'In the VPN app, disconnect and sign out (Settings → Account → Sign out), then sign in with your current password, approve the MFA prompt and click Connect.',
  },
  {
    keywords: ['wi-fi', 'wifi', 'wireless'],
    source: { doc_id: 'KB-0002', title: 'Wi-Fi connection problems', section: 'Fix' },
    answer:
      'Turn Wi-Fi off and on again. If that does not help, forget the Corp-WiFi network, join it again with your company account, and restart your laptop.',
  },
  {
    keywords: ['password', 'locked out', 'reset'],
    source: { doc_id: 'KB-0004', title: 'Password reset', section: 'Fix' },
    answer:
      'Reset it yourself in the IT Self-Service portal (Reset password), approve the MFA prompt, then sign in again on your laptop, phone email app and VPN with the new password.',
  },
  {
    keywords: ['mfa', 'authenticator', 'new phone'],
    source: { doc_id: 'KB-0006', title: 'MFA setup and new phone', section: 'Fix' },
    answer:
      'In the IT Self-Service portal, open Security → Add device and scan the QR code with the Authenticator app on your new phone.',
  },
  {
    keywords: ['printer', 'print'],
    source: { doc_id: 'KB-0009', title: 'Printer not working', section: 'Fix' },
    answer:
      'Make sure you are in the office or on VPN, tap your badge on the printer to release the job, and if it is stuck, cancel your print queue and print again.',
  },
  {
    keywords: ['outlook', 'email', 'mailbox'],
    source: { doc_id: 'KB-0010', title: 'Email and Outlook issues', section: 'Fix' },
    answer:
      'Check that webmail works in a browser. If Outlook keeps asking for a password, sign out of Outlook and sign in again with your current password, then restart it.',
  },
  {
    keywords: ['shared drive', 'shared folder', 'access denied'],
    source: { doc_id: 'KB-0013', title: 'Shared drive access', section: 'Fix' },
    answer:
      'Make sure you are in the office or on VPN and restart your laptop so new group access takes effect. If it is still denied, ask the folder owner (usually your manager) to confirm your access.',
  },
]

export function selfServiceAnswer(text: string): SelfServiceAnswer {
  const lower = text.toLowerCase()
  let best: { article: Article; hits: number } | null = null
  for (const article of ARTICLES) {
    const hits = article.keywords.filter((keyword) => lower.includes(keyword)).length
    if (hits > 0 && (!best || hits > best.hits)) best = { article, hits }
  }
  if (!best) return { answer: null, sources: [], status_reason: 'no_relevant_sources' }
  const score = Math.min(0.9, 0.55 + 0.1 * best.hits)
  return {
    answer: best.article.answer,
    sources: [{ ...best.article.source, score }],
    status_reason: null,
  }
}
