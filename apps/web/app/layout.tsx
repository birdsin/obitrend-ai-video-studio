import type { Metadata } from "next";
import "./globals.css";
import RegisterWorker from "./register-worker";

export const metadata: Metadata = {
  title: "OBITREND AI Video Studio",
  description: "Your independent AI filmmaking studio.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}<RegisterWorker/></body></html>;
}
