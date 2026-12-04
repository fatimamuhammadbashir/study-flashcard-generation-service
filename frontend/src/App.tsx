import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AppShell } from './components/AppShell'
import { ToastProvider } from './components/ToastProvider'
import DeckPage from './pages/DeckPage'
import DecksPage from './pages/DecksPage'
import FailuresPage from './pages/FailuresPage'
import HowItWorksPage from './pages/HowItWorksPage'
import NotFound from './pages/NotFound'
import WorkspacePage from './pages/WorkspacePage'

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AppShell>
          <Routes>
            <Route path="/" element={<WorkspacePage />} />
            <Route path="/decks" element={<DecksPage />} />
            <Route path="/decks/:deckId" element={<DeckPage />} />
            <Route path="/failures" element={<FailuresPage />} />
            <Route path="/how-it-works" element={<HowItWorksPage />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </AppShell>
      </ToastProvider>
    </BrowserRouter>
  )
}
