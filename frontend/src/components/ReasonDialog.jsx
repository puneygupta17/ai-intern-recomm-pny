/** Ask for a reason before a moderation action (required for rejecting a posting, optional elsewhere). */
import { useState } from 'react'

import Modal from './Modal.jsx'

export default function ReasonDialog({ title, actionLabel, required = false, onConfirm, onClose }) {
  const [reason, setReason] = useState('')
  const tooShort = required && reason.trim().length < 3
  return (
    <Modal title={title} onClose={onClose}>
      <form onSubmit={(e) => { e.preventDefault(); onConfirm(reason.trim() || null) }} className="space-y-4">
        <div>
          <label htmlFor="reason" className="label">Reason{required ? '' : ' (optional)'}</label>
          <textarea id="reason" className="input" rows={3} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
          <p className="mt-1 text-xs text-slate-500">The recruiter sees this.</p>
        </div>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button type="submit" className="btn-danger" disabled={tooShort}>{actionLabel}</button>
        </div>
      </form>
    </Modal>
  )
}
