import React, { createContext, useContext, useEffect, useMemo } from 'react';

const ThemeContext = createContext(null);

export function ThemeProvider({ children }) {
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', 'light');
    try {
      localStorage.setItem('attenddb-theme', 'light');
    } catch {
      // Ignore storage errors
    }
  }, []);

  const value = useMemo(
    () => ({
      theme: 'light',
      isDark: false,
      setTheme: () => {},
      toggleTheme: () => {},
    }),
    []
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme() {
  const ctx = useContext(ThemeContext);
  if (!ctx) {
    return { theme: 'light', isDark: false, setTheme: () => {}, toggleTheme: () => {} };
  }
  return ctx;
}

export function useChartTheme() {
  return useMemo(
    () => ({
      primary: '#005235',
      secondary: '#1B6B4A',
      warning: '#9B6F00',
      error: '#BA1A1A',
      grid: '#E0E3DE',
      axisText: '#3F4943',
      axisLine: '#BFC9C0',
      tooltipBg: '#FFFFFF',
      tooltipBorder: '#BFC9C0',
      tooltipText: '#181D1A',
    }),
    []
  );
}
