import { Html, Head, Main, NextScript } from 'next/document';

export default function Document() {
    return (
      <Html lang='en'>
        <Head>
          <meta charSet='utf-8' />
          <meta name='description' content='Learn Turkish through music' />
          <link rel='icon' href='/favicon.png' />
        </Head>

        <body>
          <Main />
          <NextScript />
        </body>
      </Html>
    );
}
