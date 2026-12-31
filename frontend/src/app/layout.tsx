import type { Metadata } from "next";
import "./globals.css";
import AuthWrapper from "@/components/ui/AuthWrapper";

export const metadata: Metadata = {
  title: "ECGenius — Academic ECG analysis",
  description: "Experimental measurements and beat classification for digital ECG CSV files.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      data-scroll-behavior="smooth"
      className="h-full antialiased"
    >
      <body className="flex flex-col bg-background text-foreground font-sans min-h-screen">
        <AuthWrapper>
          {children}
        </AuthWrapper>
      </body>
    </html>
  );
}

