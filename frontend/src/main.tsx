import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import { ApiError } from './api/client'
import App from './App'
import { ToastProvider } from './components/Toasts'
import './styles/global.css'
import { UserProvider } from './users/UserContext'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // 4xx answers (403/404) are final; only retry transient failures.
      retry: (count, error) => !(error instanceof ApiError && error.status >= 400 && error.status < 500) && count < 2,
      refetchOnWindowFocus: false,
    },
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <UserProvider>
        <ToastProvider>
          <App />
        </ToastProvider>
      </UserProvider>
    </QueryClientProvider>
  </StrictMode>,
)
