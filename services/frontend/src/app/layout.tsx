import type { Metadata } from "next";
import { Heebo } from "next/font/google";
import "./globals.css";

const heebo = Heebo({ subsets: ["hebrew", "latin"], weight: ["400", "500", "600", "700"], variable: "--font-heebo", display: "swap" });

export const metadata: Metadata = {
  title: { template: "%s · עוגן", default: "עוגן" },
  description: "ניהול מקרים חריגים בבית הספר",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="he" dir="rtl" className={heebo.variable}>
      <body>
        <div className="demo-bar" role="note">
          <span aria-hidden="true">⚠</span> <strong>מערכת הדגמה:</strong> כל השמות והאירועים בדויים. אין להזין פרטים אמיתיים של תלמידים או של צוות.
        </div>
        {children}
      </body>
    </html>
  );
}
