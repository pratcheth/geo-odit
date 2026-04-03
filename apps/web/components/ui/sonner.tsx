"use client";

import { Toaster as Sonner, ToasterProps } from "sonner";

const Toaster = ({ ...props }: ToasterProps) => {
  return (
    <Sonner
      theme="dark"
      className="toaster group"
      style={
        {
          "--normal-bg": "oklch(0.15 0.01 260)",
          "--normal-border": "oklch(1 0 0 / 10%)",
          "--normal-text": "oklch(0.93 0.01 260)",
          "--success-bg": "oklch(0.15 0.01 260)",
          "--success-border": "oklch(0.78 0.18 162 / 30%)",
          "--success-text": "oklch(0.78 0.18 162)",
          "--error-bg": "oklch(0.15 0.01 260)",
          "--error-border": "oklch(0.65 0.22 27 / 30%)",
          "--error-text": "oklch(0.65 0.22 27)",
        } as React.CSSProperties
      }
      {...props}
    />
  );
};

export { Toaster };
