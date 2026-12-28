import Link from 'next/link'
import { APP_NAME } from '@/utils/constants'

/** The product name, linking home. */
export default function Wordmark({ href = '/' }) {
  return (
    <Link href={href} className="text-[17px] font-bold leading-snug">
      {APP_NAME}
    </Link>
  )
}
