'use client'

import { createContext, useContext, useEffect, useState } from 'react'
import toast from 'react-hot-toast'
import { authApi, isSignedIn, removeOldToken } from '@/services/api'
import { getErrorMessage } from '@/utils/helpers'

const AuthContext = createContext({})

export function AuthProvider({ children }) {
  const [isAuthenticated, setIsAuthenticated] = useState(false)
  const [loading, setLoading] = useState(true)
  // The signed-in person, or null until the API has answered
  const [user, setUser] = useState(null)

  useEffect(() => {
    removeOldToken()
    setIsAuthenticated(isSignedIn())
    setLoading(false)
  }, [])

  useEffect(() => {
    if (!isAuthenticated) return
    // An ended sign-in leads to the sign-in page, as with every request.
    authApi
      .getProfile()
      .then(({ data }) => setUser(data))
      .catch(() => {})
  }, [isAuthenticated])

  const confirmEmail = async (token, password) => {
    await authApi.verifyEmail(token, password)
    setIsAuthenticated(true)
  }

  /** `code` tells a wrong password apart from an address that is not confirmed yet. */
  const login = async (credentials) => {
    try {
      await authApi.login(credentials)
      setIsAuthenticated(true)
      return { success: true }
    } catch (error) {
      return {
        success: false,
        error: getErrorMessage(error, 'Login failed'),
        code: error.response?.data?.code,
      }
    }
  }

  const register = async (userData) => {
    try {
      const data = await authApi.register(userData)
      return { success: true, data }
    } catch (error) {
      return {
        success: false,
        error: getErrorMessage(error, 'Registration failed'),
      }
    }
  }

  const logout = async () => {
    try {
      await authApi.logout()
      window.location.href = '/auth/login'
    } catch {
      // Saying "signed out" would be wrong: the sign-in still works.
      toast.error('You could not be signed out. Check your connection and try again.')
    }
  }

  return (
    <AuthContext.Provider value={{ user, isAuthenticated, loading, login, confirmEmail, register, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
