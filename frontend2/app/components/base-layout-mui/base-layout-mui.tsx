"use client";
import React from "react";
import CssBaseline from "@mui/material/CssBaseline";
import AppTheme from "../shared-theme/AppTheme";
import AppAppBar from "./components/AppAppBar";
import Footer from "./components/Footer";

export interface BaseLayoutMUIProps {
  children?: React.ReactNode;
}

export default function BaseLayoutMUI({ children }: BaseLayoutMUIProps) {
  return (
    <AppTheme {...props}>
      <CssBaseline enableColorScheme />

      <AppAppBar />
      {children}
      <Footer />
    </AppTheme>
  );
}
