import Link from 'next/link'

// The backend has no password recovery endpoint yet, so this page offers no form.
export default function ForgotPasswordPage() {
  return (
    <>
      <h1 className="text-3xl">Forgot your password?</h1>
      <p className="mt-4">
        Resetting a password by email is not available yet. Contact your administrator to regain
        access.
      </p>
      <Link href="/auth/login" className="link mt-8 inline-block">
        Back to sign in
      </Link>
    </>
  )
}
