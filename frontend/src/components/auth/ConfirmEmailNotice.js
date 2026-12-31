import toast from 'react-hot-toast'
import { useState } from 'react'
import Link from 'next/link'
import Button from '@/components/ui/Button'
import { authApi } from '@/services/api'
import { getErrorMessage } from '@/utils/helpers'

/** Shown while a new account still waits for its owner to open the emailed link. */
export default function ConfirmEmailNotice({ email, onBack }) {
  const [sending, setSending] = useState(false)

  const sendAgain = async () => {
    setSending(true)
    try {
      await authApi.resendVerification(email)
      toast.success('The link is on its way. It can take a minute.')
    } catch (error) {
      toast.error(getErrorMessage(error, 'The email could not be sent'))
    } finally {
      setSending(false)
    }
  }

  return (
    <>
      <h1 className="text-3xl">Confirm your email</h1>
      <p role="status" className="mt-4">
        We sent a link to <strong className="break-words">{email}</strong>. Open it to finish setting up your
        account, then sign in. Check your spam folder if it does not arrive.
      </p>
      <Button onClick={sendAgain} loading={sending} className="mt-8 w-full">
        Send the link again
      </Button>
      <Link href="/auth/login" onClick={onBack} className="link mt-8 inline-block">
        Back to sign in
      </Link>
    </>
  )
}
