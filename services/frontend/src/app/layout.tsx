import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = { title: "עוגן", description: "ניהול מקרים חריגים בבית הספר" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="he" dir="rtl">
      <body>
        <div className="demo-bar" role="note">מערכת הדגמה: כל הנתונים סינתטיים. אין להזין פרטים של תלמידים אמיתיים.</div>
        {children}
      </body>
    </html>
  );
}
