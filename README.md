# cluAiToolset

Mam w domu system Grenton. Logika siedzi w skryptach Lua w Object Managerze i od jakiegoś czasu piszę je z Claude.
Na początku szło opornie. Claude znał Lua, ale nie znał Grentona. Wymyślał polecenia, których Object Manager nie
przetłumaczy, a błędy wychodziły dopiero przy wysyłaniu albo na sterowniku. Do tego wszystko przeklejałem ręcznie
między czatem a Object Managerem.

Zacząłem więc badać, jak to naprawdę działa: jak Object Manager tłumaczy skrypty, co sterownik robi przy starcie,
czego nie wolno ruszać. Potem doszły narzędzia. Claude sam otwiera plik projektu, zmienia skrypty i cechy, a każdą
zmianę przepuszcza przez prawdziwy generator z Object Managera, zanim mi ją odda.

Dziś wygląda to tak. Piszę zwyczajnie, co ma działać inaczej, np. „gniazdko TV ma się wyłączać od 23:30”. Claude
dopytuje, jeśli czegoś nie wie, i oddaje nowy plik projektu z kolejnym numerem wersji. Otwieram go w Object
Managerze i klikam „Wyślij wszystko”. Mój plik zostaje nietknięty, więc zawsze mogę wrócić do poprzedniego.

Od dłuższego czasu używam tego produkcyjnie w swoim domu. Zamiast pisać i poprawiać skrypty ręcznie, robię to tym
skillem. Działa stabilnie i bez problemów, ale to nadal projekt rozwojowy. Myślę, że osobom, które nie znają dobrze
ekosystemu Grenton, może bardzo pomóc.

> **Uwaga.** Narzędzia są na etapie testów i mogą zawierać błędy. Przygotowują konfigurację, którą wysyłasz do
> sterowników swojego systemu SmartHome Grenton, a błąd w niej może sprawić, że światło, ogrzewanie albo rolety
> przestaną działać. Korzystasz z nich na własną odpowiedzialność, bez żadnej gwarancji (licencja MIT).
> Jeśli możesz, zacznij od instalacji testowej, zachowuj poprzednie pliki projektu i po każdym wysłaniu konfiguracji
> sprawdzaj, czy wszystko działa. Jeśli coś pójdzie nie tak, łatwo wrócisz do poprzedniego stanu: narzędzia
> nigdy nie nadpisują Twojego pliku projektu, więc wystarczy otworzyć go w Object Managerze i kliknąć „Wyślij
> wszystko” (szczegóły w rozdziale „Bezpieczeństwo”). To nie jest produkt firmy Grenton.

## Na start

1. Zainstaluj Claude Code: rozszerzenie do Visual Studio Code albo aplikację Claude na komputer.
2. Utwórz na komputerze folder dla swojego systemu, np. `SmartHome Grenton`.
3. W Object Managerze zapisz projekt w tym folderze (Plik → Zapisz projekt jako…).
4. Otwórz ten folder w Claude Code i napisz:

   > Przygotuj ten folder do pracy z moim systemem SmartHome Grenton. Narzędzia są tu: https://github.com/maciejs20/cluAiToolset

Claude sam pobierze narzędzia do podfolderu `cluAiToolset` w Twoim folderze i sprawdzi, czego brakuje na
komputerze. Programy, które pobiera dla narzędzi (np. Lua w systemach Windows i Linux), też trafią do tego
podfolderu. Zmiennej PATH Claude nie zmienia. Poza Twoim folderem zapisze tylko to, na co się zgodzisz, i o każdą
rzecz zapyta osobno: kopię skilla w folderze `.claude` Twojego konta i programy instalowane w systemie (np. Javę,
a na Macu Lua przez Homebrew).

Na komputerze musi być Object Manager (Claude korzysta z jego generatora kodu) i Python 3.10 lub nowszy.
Potrzebna jest też Java z kompilatorem: Claude używa tej z Object Managera, a gdy ta się nie nadaje, za Twoją
zgodą instaluje osobną. Na Macu potrzebny jest jeszcze Homebrew (https://brew.sh). Jego instalator pyta o hasło
administratora, więc instalujesz go sam w Terminalu, według instrukcji ze strony. Resztę Claude zainstaluje przez
Homebrew za Twoją zgodą.

Skill rozwijam w systemie Linux i tam jest najlepiej sprawdzony. Na Macu go testuję: zainstalowałem go
i zbudowałem nim pliki projektu (Object Manager 1.14.1). Windows jest sprawdzony najsłabiej: skill tylko
zainstalowałem (Object Manager 1.14.0).

## Jak to wygląda na co dzień

Piszesz do Claude, na przykład:

- „Termostat w salonie ma brać średnią z dwóch czujników temperatury.”
- „Wczoraj około 21:30 światło przed domem się nie zapaliło, sprawdź dlaczego.”
- „Gdy otwieram bramę garażową, światło w garażu ma mignąć.”

Co robi Claude:

- zadaje pytania, gdy czegoś nie wie – zawsze po jednym, z gotowymi odpowiedziami do kliknięcia;
- sprawdza swoją pracę na komputerze, zanim cokolwiek Ci przekaże;
- zapisuje nowy plik projektu z kolejnym numerem wersji, np. `projekt-2.2.1.omp`, w podfolderze
  `working/<projekt>/`, osobnym dla każdego projektu (np. `working/projekt/` dla instalacji produkcyjnej
  i `working/test/` dla instalacji testowej);
- w pliku `working/<projekt>/CHANGELOG.md` zapisuje krótką instrukcję dla Ciebie;
- poza folderem `working/` nie zmienia Twoich plików.

Co robisz Ty:

1. otwierasz nowy plik w Object Managerze (Plik → Otwórz projekt);
2. robisz to, o co prosi instrukcja (czasem trzeba dodać obiekt w Object Managerze – Claude opisze, gdzie kliknąć);
3. wysyłasz konfigurację do sterowników (przycisk „Wyślij wszystko”);
4. mówisz Claude, czy wszystko działa.

Claude nigdy nie zmienia Twojego pliku projektu. Każda zmiana trafia do nowego pliku, a poprzednie pliki zostają,
więc zawsze możesz wrócić do starszej wersji. Po wysłaniu konfiguracji sterownik wypisuje w logu numer wersji (gdy
w Object Managerze jest ustawiony poziom logowania) i wtedy widać, która wersja na nim działa.

## Przykładowe rozmowy

Poniżej cztery krótkie rozmowy i lista innych próśb. Nazwy sterowników, obiektów i skryptów oraz odpowiedzi
Claude są przykładowe, w Twoim projekcie będą inne. Odpowiedzi do kliknięcia są w nawiasach kwadratowych.

**Pytanie o projekt**

> **Ty:** Jakie sterowniki CLU mamy w projekcie?
>
> **Claude:** W projekcie są dwa sterowniki: CLU_A8 (CLU) i Gate_HTTP (Gate).
>
> **Ty:** Jakie moduły ma CLU_A8?
>
> **Claude:** CLU_A8 ma moduł wejść i wyjść IO8 oraz dwa moduły przekaźników.

Tu nic się nie zmienia: Claude tylko czyta projekt i nie tworzy nowego pliku.

**Nowa cecha użytkownika**

> **Ty:** Dodaj cechę użytkownika o nazwie mac, typ liczba.
>
> **Claude:** Na którym sterowniku ma być ta cecha? [CLU_A8] [Gate_HTTP]
>
> **Ty:** [CLU_A8]
>
> **Claude:** Czy cecha ma pamiętać wartość po restarcie sterownika? [Tak] [Nie]
>
> **Ty:** [Nie]
>
> **Claude:** Gotowe. Nowy plik to `test-0.0.3.omp` w folderze `working/test/`. Otwórz go w Object Managerze,
> wyślij konfigurację przyciskiem „Wyślij wszystko” i sprawdź w Object Managerze, czy cecha `mac` jest na CLU_A8.

**Zmiana działania skryptu**

> **Ty:** Co robi skrypt sterujGniazdemTv?
>
> **Claude:** Odcina zasilanie gniazda telewizora w nocy, między 1:00 a 6:00, gdy w salonie jest ciemno i przez
> godzinę nie było ruchu. O 6:00 włącza je z powrotem.
>
> **Ty:** Ma wyłączać po 23:30.
>
> **Claude:** Jak rozumieć „po 23:30”? [Od 23:30, z tymi samymi warunkami] [Zawsze o 23:30] [Od 23:30, ale tylko
> gdy jest ciemno]
>
> **Ty:** [Od 23:30, z tymi samymi warunkami]
>
> **Claude:** Gotowe: `test-0.0.4.omp`. Początek zmieniłem z 1:00 na 23:30, pozostałe warunki są te same. Otwórz
> plik, wyślij konfigurację i wieczorem sprawdź, czy gniazdo wyłącza się dopiero po godzinie bez ruchu.

**Odłączenie obiektu od sterowania**

> **Ty:** Odłącz wszystkie akcje od sufitu w salonie – ma nie być sterowany w żaden sposób.
>
> **Claude:** Znalazłem wszystkie miejsca, z których sterowany jest sufit w salonie. Jedno z nich to pojedyncze
> kliknięcie włącznika przy wejściu. Co ma robić po zmianie? [Nic] [Przełączać lampy ścienne]
>
> **Ty:** [Przełączać lampy ścienne]
>
> **Claude:** Gotowe, nowy plik jest w `working/test/`. Sufit w salonie nie jest już sterowany z żadnego miejsca.
> Po wysłaniu konfiguracji sprawdź włącznik przy wejściu: pojedyncze kliknięcie ma przełączać lampy ścienne.

Inne przykłady próśb:

- „Wypisz cechy użytkownika.”
- „Pokaż, jakie mamy skrypty.”
- „Podaj ustawienia termostatów: temperaturę zadaną i histerezę.” Claude odpowiada listą, np. salon 21,5 °C
  i 0,3 °C, gabinet 21,0 °C i 0,3 °C, łazienka 23,0 °C i 0,5 °C.
- „Po wgraniu projektu ustaw wszystkie termostaty na tryb automatyczny.” Po wysłaniu konfiguracji przy otwartym oknie
  termostat potrafi zostać w złym trybie.
- „Dodaj wyłączanie świateł, które świecą za długo.”

## Bezpieczeństwo

Tu opisuję, co narzędzia i Claude robią z Twoimi plikami i sterownikami, a czego nie robią.

**Twój plik projektu.** Claude nie zmienia ani nie nadpisuje Twojego pliku projektu. Kopiuje go do folderu
`working/<projekt>/` i pracuje na kopii. Oryginał zostaje tam, gdzie go zapisałeś.

**Gdzie Claude zapisuje pliki.** Nowe pliki projektu i instrukcje dla Ciebie trafiają tylko do podfolderu
`working/<projekt>/`. Pliki robocze (rozpakowana kopia projektu, źródła skryptów, testy, wygenerowany kod) Claude
trzyma w `cluAiToolset/work/`, w Twoim folderze, i usuwa po każdej zmianie. Narzędzia, które tylko czytają plik
projektu (np. wypisują listę sterowników), rozpakowują go na chwilę do folderu tymczasowego systemu i usuwają
zaraz po wykonaniu polecenia. Reszta Twojego folderu jest tylko do odczytu: Claude jej nie zmienia, nie przenosi
i nie usuwa.
Wyjątki to plik `CLAUDE.md` z regułami dla Claude (powstaje przy przygotowaniu folderu, potem zmienia się tylko na
Twoje polecenie) oraz podfolder `cluAiToolset`, który zmienia się przez aktualizację narzędzi, pobranie Lua do
`.local` i pliki robocze w `work`.

**Nic nie ginie.** Każda zmiana trafia do nowego pliku z kolejnym numerem wersji. Narzędzia nie nadpiszą żadnej
starszej wersji: odmawiają zapisu do istniejącego pliku `.omp`. Claude nie usuwa z projektu sterowników, modułów,
obiektów, skryptów ani cech użytkownika. Jeśli coś trzeba usunąć, robisz to sam w Object Managerze według
instrukcji od Claude.

**Sterowniki.** Żadna konfiguracja nie trafia do sterowników, dopóki sam nie otworzysz nowego pliku w Object Managerze
i nie klikniesz „Wyślij wszystko”. Claude nie wysyła do sterowników konfiguracji ani poleceń, które cokolwiek
zmieniają. Za Twoją zgodą może odczytać log sterownika, a na Twoje wyraźne polecenie także odczytać z konsoli
serwisowej informacje takie jak numer seryjny, wersja oprogramowania czy lista plików. Używa przy tym tylko poleceń
odczytu. Odczyt nie zmienia konfiguracji ani działania sterownika. Jeśli masz własny program, który zbiera logi,
w czasie odczytu może on stracić część wpisów.

**Jak wrócić do poprzedniego stanu.** Otwórz w Object Managerze poprzedni plik od Claude albo swój oryginał i kliknij
„Wyślij wszystko”. Sterowniki dostaną poprzednią konfigurację i będą działać według niej. Przy każdym uruchomieniu
sterownik ustawia wartości zapisane w projekcie, także te, które zmieniłeś wcześniej w aplikacji, na przykład
temperatury i harmonogramy termostatów oraz reguły kalendarzy. Nie wracają wartości, których projekt nie ustawia:
cechy użytkownika ustawione tak, by pamiętały wartość po restarcie, zachowują ostatnią wartość, a termostat może
zachować stan (włączony lub wyłączony) i tryb pracy. Jeśli zmiana ich dotyczyła, po powrocie sprawdź je i w razie
potrzeby ustaw ponownie.

**Co jest sprawdzane, zanim dostaniesz plik (za każdym razem).**

- Claude sprawdza nowy plik na komputerze: uruchamia testy kodu i generator kodu z Object Managera, kontroluje
  składnię i porównuje plik z poprzednim. Plik trafia do Ciebie tylko wtedy, gdy porównanie pokazuje wyłącznie
  zamierzone zmiany.
- Zmianę, która wpływa na działanie (logika skryptów, polecenia zdarzeń, wartości właściwości), sprawdza dodatkowo
  druga, niezależna sesja Claude, która dostaje tylko samą zmianę i wyniki sprawdzeń, bez toku rozumowania pierwszej.
  Proste zmiany (nowa cecha użytkownika, zmiana nazwy, nowy timer) Claude sprawdza sam według listy kontrolnej
  i zapisuje to w pliku `CHANGELOG.md`.
- Do każdego pliku Claude dołącza tabelę sterowników z numerami seryjnymi. Jeśli Object Manager pokaże inne numery
  albo poprosi o przypisanie sterowników lub o klucz, kliknij „Anuluj”: otwarty jest inny projekt i nic nie zostanie
  wysłane do niewłaściwej instalacji.
- Żadne z tych sprawdzeń nie zastępuje próby w domu. Po wysłaniu konfiguracji sprawdź, czy działa to, co Claude
  opisał.

**Klucz projektu.** Plik projektu (`.omp`) zawiera klucz zabezpieczający Twoją instalację. Narzędzia i Claude nigdy
go nie wypisują, nie pokazują w rozmowie ani nie zapisują w instrukcjach, a druga sesja, która sprawdza zmianę,
dostaje tylko materiały bez klucza. Kopie pliku w `working/` i rozpakowana kopia w plikach roboczych zawierają ten
sam klucz; pliki robocze Claude usuwa po zakończeniu zmiany. Nie wysyłaj plików projektu obcym osobom i nie
publikuj ich w internecie. Jeśli Twój folder jest repozytorium git, Claude zapisuje w nim tylko pliki
`CHANGELOG.md`, bez plików projektu, i przed każdym zapisem pyta Cię o zgodę. Claude działa przez internet: pliki,
które czyta (skrypty, nazwy obiektów, logi), trafiają do usługi Claude tak jak cała rozmowa.

**Co się instaluje i gdzie.** Narzędzia (klon repozytorium) i programy pobrane dla nich (Lua w systemach Windows
i Linux) trafiają do podfolderu `cluAiToolset` w Twoim folderze. Narzędzia nie zmieniają zmiennej PATH ani profilu
powłoki. Poza Twoim folderem Claude zapisze tylko to, na co się zgodzisz, i o każdą rzecz zapyta osobno: kopię
instrukcji dla Claude (tzw. skill) w folderze `.claude` Twojego konta oraz programy instalowane w systemie, na
przykład Javę albo, na Macu, Lua przez Homebrew. Samego Homebrew Claude nie instaluje – instalujesz go sam. Jeśli
wolisz zainstalować wszystko samodzielnie, zobacz rozdział „Instalacja ręczna (dla zaawansowanych)”.

Te zabezpieczenia zmniejszają ryzyko, ale go nie usuwają. Zacznij od instalacji testowej, zachowuj poprzedni plik
projektu i po każdym wysłaniu konfiguracji sprawdzaj, czy wszystko działa.

## Dobrze wiedzieć

- **Zmiany w Object Managerze.** Jeśli od ostatniego pliku od Claude zmieniłeś coś w Object Managerze, zapisz
  projekt i powiedz o tym Claude. Inaczej nowy plik nie będzie zawierał Twoich zmian.
- **Log sterownika.** Jeśli w Object Managerze nie jest włączony poziom logowania, sterownik nie wysyła logu
  skryptów.
- **Czego Claude nie zrobi sam.** Nie doda nowych modułów ani obiektów innych niż timery (np. termostatu czy czujnika
  obecności) i nie usunie z projektu modułu, obiektu, skryptu ani cechy użytkownika – to robisz w Object Managerze
  według instrukcji od Claude. Na Twoją prośbę Claude sam zmieni nazwy sterowników, obiektów i skryptów.

## Dla Claude

Pierwsza wiadomość użytkownika przychodzi, zanim skill zostanie zainstalowany.

„Folder systemu” to folder, w którym Cię uruchomiono. Wszystko, co instalujesz, trafia do niego. Nie zmieniaj PATH
ani profilu powłoki. Za zgodą użytkownika, pytając o każdą rzecz osobno, wolno Ci tylko dwie rzeczy poza folderem
systemu: zapisać globalną kopię skilla w `~/.claude/skills` i zainstalować program w systemie (JDK, formuły Homebrew,
apt, winget). Samego Homebrew instaluje użytkownik.

Wykonaj po kolei:

1. Jeśli w folderze systemu nie ma jeszcze podfolderu `cluAiToolset`, sklonuj do niego repozytorium
   (`git clone https://github.com/maciejs20/cluAiToolset cluAiToolset`). Podfolder leży w folderze użytkownika, więc
   nie musisz pytać.
2. Uruchom `python3 -I cluAiToolset/tools/setup.py --check` (w systemie Windows `py -3 -I ...`) i przekaż
   użytkownikowi, czego brakuje. `setup.py` sam szuka Object Managera w zwykłych miejscach (Program Files, Pulpit,
   Pobrane, Aplikacje) i używa jego Javy; gdy znajdzie kilka, wypisuje wszystkie, a wtedy zapytaj użytkownika,
   którego używa do wysyłania konfiguracji. Lua w systemie Windows i Linux (Debian, Ubuntu) pobierzesz
   do `cluAiToolset/.local/lua/` poleceniem
   `setup.py --fetch-lua` (bez pytania; to polecenie nie instaluje skilla). Za zgodą uruchom `setup.py` bez
   `--check`: zapisuje kopię skilla w `~/.claude/skills/grenton-clu` z wpisanymi ścieżkami narzędzi, Pythona
   i Object Managera. W macOS Homebrew bywa poza PATH; `setup.py` podaje pełną ścieżkę do `brew`. Gdy `python3` jest
   starszy niż 3.10 (macOS ma 3.9), `setup.py` podaje ścieżkę nowszego Pythona; uruchamiaj nim wszystkie narzędzia.
3. Dalej postępuj według `cluAiToolset/skills/grenton-clu/SKILL.md`. Do użytkownika mów zwykłym językiem, bez poleceń.

## Instalacja ręczna (dla zaawansowanych)

Jeśli wolisz zainstalować wszystko sam, tak jak zwykle instalujesz programy w systemie, narzędzia też będą z tym
działać. Sklonuj repozytorium w dowolne miejsce, np. do `~/cluAiToolset`, i zainstaluj skill poleceniem
`python3 -I ~/cluAiToolset/tools/setup.py` albo skopiuj `skills/grenton-clu` do `~/.claude/skills/`. Jeśli
kopiujesz, ustaw zmienną `CLUAI_HOME` na folder narzędzi.
Potrzebujesz Pythona 3.10 lub nowszego, Javy (JDK 11 lub nowszego albo Javy dołączonej do Object Managera, jeśli ma
kompilator) i Lua 5.3 (w macOS 5.4).

- Linux (Debian, Ubuntu): `sudo apt install lua5.3 default-jdk`.
- macOS: `brew install lua@5.4 openjdk python`. Homebrew instalujesz sam według instrukcji ze strony https://brew.sh.
- Windows: pobierz `lua-5.3.6_Win64_bin.zip` ze strony luabinaries.sourceforge.net, rozpakuj i dodaj folder do
  PATH (albo uruchom w folderze narzędzi `py -3 -I tools\luatools.py --fetch`; to polecenie pobierze Lua do
  `.local\lua` w folderze narzędzi). JDK 11 lub nowszy zainstaluj osobno (np. Eclipse Temurin) albo użyj Javy
  z Object Managera 1.14.

Narzędzia znajdują programy w tej kolejności: zmienne `CLUAI_LUA` i `CLUAI_LUAC` (pełne ścieżki do `lua` i `luac`),
folder `.local/lua` w folderze narzędzi, potem PATH i znane miejsca (np. foldery Homebrew). Object Managera wskazujesz
zmienną `OM_HOME` (albo opcją `--om-home`); bez niej `setup.py` szuka go sam. Zmienną `CLUAI_HOME` ustaw na folder
narzędzi, jeśli skopiowałeś skill ręcznie, zamiast uruchomić `setup.py`. Skill szuka narzędzi najpierw w podfolderze
`cluAiToolset` folderu, w którym uruchomiono Claude, potem w ścieżce zapisanej przez `setup.py`, na końcu w
`CLUAI_HOME`.

## Dokumentacja techniczna

Dokumentacja techniczna dla Claude i dla osób rozwijających narzędzia jest w folderze `docs/` (po angielsku).
Reguły pracy Claude są w pliku `skills/grenton-clu/SKILL.md`, a lista zmian w pliku `CHANGELOG.md`.

## Licencja

MIT, zobacz plik `LICENSE`. Oprogramowanie jest dostarczane „tak jak jest”, bez gwarancji.
