import type { Metadata } from "next";
import { Heebo } from "next/font/google";
import "./globals.css";

const heebo = Heebo({ subsets: ["hebrew", "latin"], weight: ["400", "500", "600", "700"], variable: "--font-heebo", display: "swap" });

export const metadata: Metadata = { title: "עוגן", description: "ניהול מקרים חריגים בבית הספר" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="he" dir="rtl" className={heebo.variable}>
      <body>
        <div className="demo-bar" role="note">מערכת הדגמה: כל הנתונים סינתטיים. אין להזין פרטים של תלמידים אמיתיים.</div>
        {children}
      </body>
    </html>
  );
}
