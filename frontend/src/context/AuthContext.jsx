import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import {
  clearStoredToken,
  getStoredToken,
  setOnUnauthorized,
  setStoredToken,
} from "../services/apiClient.js";
import {
  fetchCurrentUser,
  loginUser,
  registerStudent,
} from "../services/authService.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => getStoredToken());
  const [user, setUser] = useState(null);
  const [loadingAuth, setLoadingAuth] = useState(() =>
    Boolean(getStoredToken())
  );

  const logout = useCallback(() => {
    clearStoredToken();
    setToken(null);
    setUser(null);
  }, []);

  // Register global 401 handler for authenticated API calls.
  useEffect(() => {
    const unsubscribe = setOnUnauthorized(logout);
    return unsubscribe;
  }, [logout]);

  // Restore session from sessionStorage on initial mount.
  useEffect(() => {
    const existingToken = getStoredToken();
    if (!existingToken) {
      setToken(null);
      setUser(null);
      setLoadingAuth(false);
      return;
    }

    const controller = new AbortController();
    setLoadingAuth(true);

    async function initializeSession() {
      try {
        const currentUser = await fetchCurrentUser(controller.signal);
        if (!controller.signal.aborted) {
          setToken(existingToken);
          setUser(currentUser);
        }
      } catch (err) {
        if (err.name === "AbortError") {
          return;
        }
        clearStoredToken();
        if (!controller.signal.aborted) {
          setToken(null);
          setUser(null);
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoadingAuth(false);
        }
      }
    }

    initializeSession();
    return () => controller.abort();
  }, []);

  const login = useCallback(async (email, password) => {
    const data = await loginUser({ email, password });
    const accessToken = data?.access_token;

    if (!accessToken) {
      throw new Error("Login did not return an access token.");
    }

    setStoredToken(accessToken);

    try {
      const currentUser = await fetchCurrentUser();
      setToken(accessToken);
      setUser(currentUser);
      return currentUser;
    } catch (err) {
      clearStoredToken();
      setToken(null);
      setUser(null);
      throw err;
    }
  }, []);

  const register = useCallback(async (fullName, email, password) => {
    return registerStudent({ fullName, email, password });
  }, []);

  const isAuthenticated = Boolean(token && user);
  const isStaff = Boolean(isAuthenticated && user?.role === "STAFF");

  const value = useMemo(
    () => ({
      token,
      user,
      loadingAuth,
      isAuthenticated,
      isStaff,
      login,
      register,
      logout,
    }),
    [token, user, loadingAuth, isAuthenticated, isStaff, login, register, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return context;
}
