import type { AppProps } from "next/app";
import "../styles/globals.css";
import Image from "next/image";

export default function App({ Component, pageProps }: AppProps) {
  return (
    <>
      <div className="container">
        <div className="header">
          <Image src="/logo.png" alt="LiveMinutes" width={36} height={36} className="logo" />
          <h3>LiveMinutes</h3>
        </div>
      </div>
      <Component {...pageProps} />
    </>
  );
}
