import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "OBITREND AI Video Studio",
  description: "Your independent AI filmmaking studio.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
