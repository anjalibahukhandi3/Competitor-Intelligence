import Link from 'next/link'
import { APP_NAME } from '@/utils/constants'

/** The product name, linking home. */
export default function Wordmark({ href = '/' }) {
  return (
    <Link href={href} className="font-display font-semibold tracking-[-0.022em] whitespace-nowrap max-[380px]:whitespace-normal text-lg leading-tight">
      {APP_NAME}
    </Link>
  )
}
