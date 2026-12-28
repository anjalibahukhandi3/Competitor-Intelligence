# Competitor Intelligence Frontend

The web dashboard, built with Next.js 15, React 19, and Tailwind CSS.

## Tech Stack

- **Next.js 15** - React framework with App Router
- **React 19** - Latest React with server components
- **JavaScript** - No TypeScript dependency
- **Tailwind CSS** - Utility-first CSS framework
- **Axios** - HTTP client with JWT interceptor
- **React Hook Form** - Form management
- **Framer Motion** - Dialog and mobile menu transitions
- **Lucide React** - Icons
- **three.js** - 3D views, loaded only on the pages that use them
- **React Hot Toast** - Toast notifications

## Design

- Colours are defined once, as CSS variables in `src/app/globals.css` (light and dark), and used through Tailwind names such as `bg-paper`, `text-muted` and `border-line`. Components need no `dark:` variants.
- The yellow `marked` style means new or current: text added to a competitor's page, and the page you are on. Do not use it as decoration.
- The typeface, Schibsted Grotesk, is bundled in `src/app/fonts` under the Open Font License.
- `ThemeSwitch` is in every page header. The theme is applied by a small script in `src/app/layout.js` before the first paint.
- 3D views share `src/components/three/stage.js` (drag, sizing, pausing off screen, cleanup). Each has a plain version for browsers without WebGL.
- Motion is switched off when the system asks for reduced motion.
- The pictures in `src/assets/preview` are screenshots of the app with sample data. Retake them when those screens change.
- API errors show a toast from `src/services/api.js`. Pages do not show their own, except for requests sent with `skipErrorToast`.

## Project Structure

```
src/
├── app/                 # Next.js App Router
│   ├── auth/           # Authentication pages
│   ├── (dashboard)/    # Signed-in pages
│   ├── fonts/          # Bundled typeface
│   └── layout.js       # Root layout
├── components/         # Reusable components
│   ├── changes/       # Detected changes
│   ├── competitors/, reports/, monitoring/, dashboard/, landing/
│   ├── layout/        # Navigation and page frame
│   ├── ui/            # UI components
│   └── forms/         # Form components
├── contexts/          # React contexts
├── hooks/             # Custom hooks
├── services/          # API services
└── utils/             # Utility functions
```

## Getting Started

1. Install dependencies:
```bash
npm install
```

2. Copy environment variables:
```bash
cp .env.example .env.local
```

3. Update environment variables in `.env.local`

4. Run the development server:
```bash
npm run dev
```

5. Open [http://localhost:3000](http://localhost:3000)

## Environment Variables

- `NEXT_PUBLIC_API_BASE_URL` - Backend API URL
- `NEXT_PUBLIC_APP_NAME` - Application name

## Development Guidelines

- Use functional components with hooks
- Implement proper error boundaries
- Follow responsive design principles
- Use semantic HTML elements
- Maintain consistent spacing and typography
- Implement loading states for better UX
- Use proper TypeScript types (if migrating)

## Building for Production

```bash
npm run build
npm start
```

## API Integration

The frontend integrates with the FastAPI backend running on `http://127.0.0.1:8000`. All API calls include automatic JWT token management and error handling.