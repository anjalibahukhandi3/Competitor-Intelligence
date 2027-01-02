import TextPage from '@/components/layout/TextPage'
import { APP_NAME } from '@/utils/constants'

export const metadata = { title: `Privacy Policy, ${APP_NAME}` }

// A starting text. Have it reviewed before real customers sign up, then remove isDraft.
// Keep it in step with what the backend stores and which services it calls.
const SECTIONS = [
  ['What is stored', 'Your email address, your name and company if you give them, a protected form of your password, the competitors you add, copies and pictures of their public pages, the changes found, and your reports.'],
  ['Alerts', 'If you turn alerts on, the email address, Slack address or WhatsApp number you enter is stored to send them.'],
  ['Other services', 'Public pages are fetched and searched with outside services, and their text is sent to an AI model that writes the summaries, reports and answers. Questions you type under Ask your data go to that model with the saved facts needed to answer them.'],
  ['In your browser', 'Your sign-in and your choice of light or dark theme are kept in this browser. The sign-in is a cookie that ends when you sign out. There are no advertising or tracking cookies.'],
  ['When something fails', 'Details of the error may be sent to an error reporting service, so that it can be fixed. They leave out what you typed and your sign-in.'],
  ['Removing data', 'Deleting a competitor removes its checks, pictures and reports. Deleting your account under Settings removes everything in it. Copies in backups are removed when the backups expire, normally after 14 days.'],
]

export default function PrivacyPage() {
  return (
    <TextPage
      title="Privacy Policy"
      intro={`What ${APP_NAME} stores about you, and why.`}
      sections={SECTIONS}
      isDraft
    />
  )
}
