import { create } from 'zustand'
import type { User } from '../api/types'

interface AuthState {
  user: User | null
  accessToken: string | null
  refreshToken: string | null
  isAuthenticated: boolean
  isLoading: boolean
  authView: 'login' | 'register'
  appView: 'main' | 'profile' | 'admin' | 'tmu-prediction'

  setAuthView: (view: 'login' | 'register') => void
  setAppView: (view: 'main' | 'profile' | 'admin' | 'tmu-prediction') => void
  login: (user: User, access: string, refresh: string) => void
  logout: () => void
  hydrateFromStorage: () => void
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  accessToken: null,
  refreshToken: null,
  isAuthenticated: false,
  isLoading: true,
  authView: 'login',
  appView: 'main',

  setAuthView: (view) => set({ authView: view }),
  setAppView: (view) => set({ appView: view }),

  login: (user, access, refresh) => {
    localStorage.setItem('access_token', access)
    localStorage.setItem('refresh_token', refresh)
    localStorage.setItem('user', JSON.stringify(user))
    set({
      user,
      accessToken: access,
      refreshToken: refresh,
      isAuthenticated: true,
      isLoading: false,
    })
  },

  logout: () => {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    localStorage.removeItem('user')
    set({
      user: null,
      accessToken: null,
      refreshToken: null,
      isAuthenticated: false,
      isLoading: false,
      authView: 'login',
      appView: 'main',
    })
  },

  hydrateFromStorage: () => {
    const access = localStorage.getItem('access_token')
    const refresh = localStorage.getItem('refresh_token')
    const userStr = localStorage.getItem('user')

    if (access && refresh && userStr) {
      try {
        const user = JSON.parse(userStr) as User
        set({
          user,
          accessToken: access,
          refreshToken: refresh,
          isAuthenticated: true,
          isLoading: false,
        })
      } catch {
        set({ isLoading: false })
      }
    } else {
      set({ isLoading: false })
    }
  },
}))
