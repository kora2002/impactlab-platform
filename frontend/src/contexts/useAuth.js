import { createContext, useContext } from "react";

export const AuthContext = createContext(null);

/**
 * Hook personnalisé
 */
export function useAuth() {
  return useContext(AuthContext);
}
