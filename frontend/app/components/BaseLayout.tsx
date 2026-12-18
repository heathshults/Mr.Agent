"use client";
import CssBaseline from "@mui/material/CssBaseline";
import type { ReactNode } from "react";
import AppTheme from "../../shared-theme/AppTheme";
import Footer from "./Footer";

export interface BaseLayoutMUIProps {
  children?: ReactNode;
}

export default function BaseLayoutMUI({ children }: BaseLayoutMUIProps) {
  return (
    <AppTheme>
      <CssBaseline enableColorScheme />

      {children}
      <Footer />
    </AppTheme>
  );
}
