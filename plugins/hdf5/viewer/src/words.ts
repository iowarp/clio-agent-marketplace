/** What the page says outside h5web, in the languages CLIO is in. */
const WORDS = {
  en: {
    table: 'Table',
    plot: 'Plot',
    image: 'Image',
    attributes: 'Attributes',
    explorer: 'Explorer',
    showAs: 'Show as',
    scalar: 'scalar',
    slice: 'The slice you see',
    whole: 'The whole dataset',
    picture: 'What you see, as a picture',
    classic: 'This is a classic NetCDF file; the array viewer reads NetCDF-4, which is HDF5.',
    preparing: 'Getting ready. The first time, CLIO installs what reads HDF5 files.',
    failed: 'This file cannot be shown.',
    retry: 'Try again',
  },
  es: {
    table: 'Tabla',
    plot: 'Gráfico',
    image: 'Imagen',
    attributes: 'Atributos',
    explorer: 'Explorador',
    showAs: 'Mostrar como',
    scalar: 'escalar',
    slice: 'El corte que ves',
    whole: 'Todo el conjunto de datos',
    picture: 'Lo que ves, como imagen',
    classic:
      'Este es un archivo NetCDF clásico; el visor de matrices lee NetCDF-4, que es HDF5.',
    preparing: 'Preparando. La primera vez, CLIO instala lo que lee los archivos HDF5.',
    failed: 'Este archivo no se puede mostrar.',
    retry: 'Reintentar',
  },
  el: {
    table: 'Πίνακας',
    plot: 'Γράφημα',
    image: 'Εικόνα',
    attributes: 'Χαρακτηριστικά',
    explorer: 'Εξερεύνηση',
    showAs: 'Εμφάνιση ως',
    scalar: 'βαθμωτό',
    slice: 'Η τομή που βλέπετε',
    whole: 'Ολόκληρο το σύνολο δεδομένων',
    picture: 'Αυτό που βλέπετε, ως εικόνα',
    classic:
      'Αυτό είναι κλασικό αρχείο NetCDF· το πρόγραμμα προβολής πινάκων διαβάζει NetCDF-4, που είναι HDF5.',
    preparing: 'Προετοιμασία. Την πρώτη φορά, το CLIO εγκαθιστά ό,τι διαβάζει αρχεία HDF5.',
    failed: 'Αυτό το αρχείο δεν μπορεί να εμφανιστεί.',
    retry: 'Δοκιμή ξανά',
  },
  ja: {
    table: '表',
    plot: 'グラフ',
    image: '画像',
    attributes: '属性',
    explorer: 'エクスプローラー',
    showAs: '表示形式',
    scalar: 'スカラー',
    slice: '表示中のスライス',
    whole: 'データセット全体',
    picture: '表示中の内容の画像',
    classic:
      'これはクラシックNetCDFファイルです。配列ビューアーが読み取るのはNetCDF-4（HDF5）です。',
    preparing: '準備中です。初回は、HDF5ファイルを読み取るものをCLIOがインストールします。',
    failed: 'このファイルは表示できません。',
    retry: '再試行',
  },
};

export type Words = (typeof WORDS)['en'];

export function wordsFor(locale: string): Words {
  return WORDS[locale.split('-')[0] as keyof typeof WORDS] ?? WORDS.en;
}
