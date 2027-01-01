import "@fontsource-variable/inter/index.css";
import "./globals.css";

export const metadata = {
  title: "ILIACode · Coding Workspace",
  description: "Sovereign AI coding assistant platform (Brique 6)",
  icons: {
    icon: "/logo_ilia_code.jpeg",
  },
};

const themeScript = `(function(){try{var t=localStorage.getItem("iliacode.theme");if(t==="dark"||t==="light"){document.documentElement.dataset.theme=t;}else{document.documentElement.dataset.theme="light";}}catch(e){}})();`;

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" data-theme="light" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
