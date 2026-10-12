export interface StudentTip {
  id: number
  text: string
  tag?: string
}

export const STUDENT_TIPS: StudentTip[] = [
  {
    id: 1,
    text: 'Malé výdaje se rychle nasčítají. Zapisuj i drobnosti jako kafe nebo svačiny – dělají velký rozdíl.',
    tag: 'Zapisování',
  },
  {
    id: 2,
    text: 'Menza šetří peníze i čas. Dotovaný oběd v menze tě často vyjde na třetinu ceny běžné restaurace.',
    tag: 'Menza & Jídlo',
  },
  {
    id: 3,
    text: 'Pravidlo 24 hodin: Před impulzivním nákupem počkej do druhého dne. Často zjistíš, že věc nepotřebuješ.',
    tag: 'Nákupy',
  },
  {
    id: 4,
    text: 'Využívej ISIC naplno. Studentské slevy na dopravu, software, vstupy i jídlo ti měsíčně ušetří stovky korun.',
    tag: 'Slevy',
  },
  {
    id: 5,
    text: 'Udělej si revizi předplatných. Streamovací služby a hudební aplikace sdílej v rodinném nebo studentském plánu.',
    tag: 'Předplatná',
  },
  {
    id: 6,
    text: 'Vaření do krabiček není ostuda, ale superschopnost. Uvařit 3 porce naráz ušetří čas během semestru i peníze.',
    tag: 'Vaření',
  },
  {
    id: 7,
    text: 'Vytvoř si železnou rezervu. I odložených 500 Kč měsíčně tě podrží, když se rozbije notebook nebo telefon.',
    tag: 'Rezerva',
  },
  {
    id: 8,
    text: 'Nakupuj učebnice a skripta z druhé ruky od starších ročníků a po zkoušce je pošli zase dál.',
    tag: 'Škola',
  },
  {
    id: 9,
    text: 'Plánuj nákupy se seznamem a nechoď do obchodu hladový – snížíš tím zbytečné utrácení až o 30 %.',
    tag: 'Supermarket',
  },
  {
    id: 10,
    text: 'Studentský účet zdarma je základ. Neplať bance žádné poplatky za vedení účtu ani za výběry z bankomatů.',
    tag: 'Bankovnictví',
  },
  {
    id: 11,
    text: 'Sleduj svůj denní limit. Když dnes utratíš méně, zbyde ti víc na páteční posezení s přáteli nebo víkendový výlet.',
    tag: 'Denní limit',
  },
  {
    id: 12,
    text: 'Nastav si cíl na spoření. Ať už jde o kauci na byt, letní festival nebo Erasmus, s konkrétním cílem se šetří snáz.',
    tag: 'Cíle',
  },
  {
    id: 13,
    text: 'Univerzitní knihovny nabízejí víc než knihy – mívají zdarma tiché studovny, Wi-Fi i přístup k placeným databázím.',
    tag: 'Univerzita',
  },
  {
    id: 14,
    text: 'Zkouškové období bývá drahé kvůli dovážkám jídla. Připrav si mrazák se zásobami před začátkem zkoušek.',
    tag: 'Zkouškové',
  },
  {
    id: 15,
    text: 'Před koncem semestru zkontroluj nevyužité kredity na tiskárnách a ISIC kartě.',
    tag: 'Kredity',
  },
  {
    id: 16,
    text: 'Větší nákupy plánuj na začátek měsíce po příchodu stipendia nebo výplaty z brigády, ne na konec.',
    tag: 'Plánování',
  },
]

export function getRandomStudentTip(excludeId?: number): StudentTip {
  const pool = excludeId !== undefined
    ? STUDENT_TIPS.filter((t) => t.id !== excludeId)
    : STUDENT_TIPS
  const index = Math.floor(Math.random() * pool.length)
  return pool[index] || STUDENT_TIPS[0]
}
