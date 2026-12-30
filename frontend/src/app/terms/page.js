import TextPage from '@/components/layout/TextPage'
import { APP_NAME } from '@/utils/constants'

export const metadata = { title: `Terms of Service, ${APP_NAME}` }

// A starting text. Have it reviewed before real customers sign up, then remove isDraft.
const SECTIONS = [
  ['Your account', 'Give a working email address, keep your password to yourself, and tell us if someone else has used your account.'],
  ['What you may track', 'Add only public web pages, and only where you are allowed to. Do not use the service to get around a login, a paywall or a website’s own rules.'],
  ['What you get', 'The service reads the pages you choose, compares them with earlier copies and writes summaries and reports. Parts of these are written by an AI model and can be wrong or incomplete, so check the source before you act on them.'],
  ['Your content', 'The competitors, notes and settings you add stay yours. We use them only to run the service for you.'],
  ['Availability', 'Checks can be late or fail, for example when a website blocks them or is down. The service is offered as it is.'],
  ['Ending it', 'You can stop using the service at any time. An account that is used to harm others or break these terms can be closed.'],
]

export default function TermsPage() {
  return (
    <TextPage
      title="Terms of Service"
      intro={`What you agree to when you use ${APP_NAME}.`}
      sections={SECTIONS}
      isDraft
    />
  )
}
