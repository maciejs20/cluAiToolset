# cluAiToolset

Zmieniaj działanie swojego systemu SmartHome Grenton, rozmawiając z Claude. Mówisz zwykłymi słowami, co ma
działać inaczej, a Claude przygotowuje nowy plik projektu dla Object Managera. Ty tylko otwierasz ten plik
i wysyłasz konfigurację do sterowników.

Nie musisz programować ani wpisywać żadnych poleceń.

> **Uwaga.** Narzędzia są na etapie testów i mogą zawierać błędy. Zmieniają konfigurację sterowników
> Twojego systemu SmartHome Grenton. Błąd może wyłączyć światło, ogrzewanie albo
> rolety. Korzystasz z nich na własną odpowiedzialność, bez żadnej gwarancji (licencja MIT).
> Jeśli możesz, zacznij od instalacji testowej, zachowuj poprzednie pliki projektu i po każdym wysłaniu konfiguracji
> sprawdzaj, czy wszystko działa. To nie jest produkt firmy Grenton.

## Na start

1. Zainstaluj Claude Code: rozszerzenie do Visual Studio Code albo aplikację Claude na komputer.
2. Utwórz na komputerze folder dla swojego systemu, np. `SmartHome Grenton`.
3. W Object Managerze zapisz swój projekt w tym folderze (Plik → Zapisz projekt jako…).
4. Otwórz ten folder w Claude Code i napisz:

   > Przygotuj ten folder do pracy z moim systemem SmartHome Grenton. Narzędzia są tu: https://github.com/maciejs20/cluAiToolset

Claude sam pobierze narzędzia do podfolderu `cluAiToolset` w Twoim folderze i sprawdzi, czego brakuje na
komputerze. Wszystko, co sam pobierze (np. program Lua), trafia do tego folderu. Niczego nie dopisuje do zmiennej PATH.
Poza Twoim folderem zapisze tylko to, na co się zgodzisz, a o każdą rzecz zapyta osobno: kopię skilla w folderze
`.claude` Twojego konta i instalacje w systemie (Homebrew, Java).

Na komputerze muszą być zainstalowane: Object Manager (Claude korzysta z jego generatora kodu), Java i Python.
Na Macu potrzebny jest też Homebrew (https://brew.sh). Jego instalator pyta o hasło administratora, więc
instalujesz go sam w Terminalu, według instrukcji ze strony. Resztę Claude zainstaluje przez Homebrew za Twoją
zgodą. Narzędzia sprawdzono w systemie Linux; w systemach Windows i macOS jeszcze ich nie testowano.

## Jak to wygląda na co dzień

Piszesz do Claude, na przykład:

- „Termostat w salonie ma brać średnią z dwóch czujników temperatury.”
- „Wczoraj około 21:30 światło przed domem się nie zapaliło, sprawdź dlaczego.”
- „Gdy otwieram bramę garażową, światło w garażu ma mignąć.”

Claude:

- zadaje pytania, gdy czegoś nie wie – zawsze po jednym, z gotowymi odpowiedziami do kliknięcia;
- sprawdza swoją pracę na komputerze, zanim cokolwiek Ci przekaże;
- zapisuje nowy plik projektu z kolejnym numerem wersji, np. `projekt-2.2.1.omp`, w podfolderze
  `working/<projekt>/`, osobnym dla każdego projektu (np. `working/projekt/` dla instalacji produkcyjnej
  i `working/test/` dla instalacji testowej);
- w pliku `working/<projekt>/CHANGELOG.md` zapisuje krótką instrukcję dla Ciebie;
- poza folderem `working/` niczego nie zmienia.

Ty:

1. otwierasz nowy plik w Object Managerze (Plik → Otwórz projekt);
2. robisz to, o co prosi instrukcja (czasem trzeba dodać obiekt w Object Managerze – Claude opisze, gdzie kliknąć);
3. wysyłasz konfigurację do sterowników (przycisk „Wyślij wszystko”);
4. mówisz Claude, czy wszystko działa.

Claude nigdy nie zmienia Twojego pliku projektu. Każda zmiana trafia do nowego pliku, a poprzednie pliki zostają,
więc zawsze możesz wrócić do starszej wersji. Po wysłaniu konfiguracji sterownik zapisuje w logu numer wersji, więc
wiadomo, która wersja na nim działa.

## Bezpieczeństwo

Poniżej jest wszystko, co narzędzia robią i czego nie robią z Twoimi plikami i sterownikami.

**Twój plik projektu.** Claude nie zmienia ani nie nadpisuje Twojego pliku projektu. Kopiuje go do folderu
`working/<projekt>/` i pracuje na kopii. Oryginał zostaje tam, gdzie go zapisałeś.

**Gdzie Claude pisze.** Tylko w podfolderze `working/<projekt>/`. Wszystko inne w Twoim folderze jest tylko do
odczytu: Claude tego nie zmienia, nie przenosi i nie usuwa. Jedyny wyjątek to plik `CLAUDE.md` z regułami dla Claude,
który zmieniasz Ty albo Claude na Twoje polecenie, oraz podfolder `cluAiToolset` z narzędziami, zmieniany tylko przez
aktualizację narzędzi.

**Nic nie ginie.** Każda zmiana trafia do nowego pliku z kolejnym numerem wersji. Narzędzia odmawiają zapisu do
istniejącego pliku `.omp`, więc starszych wersji nie da się nadpisać. Claude nie usuwa niczego z Twojego projektu
w Object Managerze; usuwanie robisz sam według jego instrukcji.

**Sterowniki.** Żadna konfiguracja nie trafia do sterowników, dopóki sam nie otworzysz nowego pliku w Object Managerze
i nie klikniesz „Wyślij wszystko”. Claude nie wysyła do sterowników konfiguracji ani żadnych poleceń. Jedyne, co może
zrobić ze sterownikiem, to odczytać jego log, i tylko za Twoją zgodą. Odczyt niczego na sterowniku nie zmienia.

**Jak wrócić do poprzedniego stanu.** Otwórz w Object Managerze poprzedni plik od Claude albo swój oryginał i kliknij
„Wyślij wszystko”. Sterowniki dostaną poprzednią konfigurację i wrócą do poprzedniego działania. Z powrotem nie wracają
wartości, które sterowniki zapamiętują same: cechy użytkownika z opcją „pamiętaj po restarcie”, kalendarze i ustawienia
termostatów zmienione w aplikacji. Jeśli zmiana ich dotyczyła, po powrocie sprawdź je i w razie potrzeby ustaw
ponownie.

**Sprawdzenia przed każdym przekazaniem pliku.**

- Claude sprawdza nowy plik na komputerze: testy kodu, generator kodu z Object Managera, kontrola składni i porównanie
  z poprzednim plikiem, które pokazuje wyłącznie zamierzone zmiany.
- Zmianę, która wpływa na działanie (logika skryptów, polecenia zdarzeń, wartości właściwości), sprawdza dodatkowo
  osobny przegląd przez drugą, niezależną instancję Claude. Przy prostych zmianach (nowa cecha użytkownika, zmiana
  nazwy, nowy timer) Claude sprawdza je sam według listy kontrolnej i zapisuje to w instrukcji dla Ciebie.
- Do każdego pliku Claude dołącza tabelę sterowników z numerami seryjnymi. Jeśli Object Manager pokaże inne numery
  albo poprosi o przypisanie sterowników lub o klucz, kliknij „Anuluj”: otwarty jest inny projekt i nic nie zostanie
  wysłane do niewłaściwej instalacji.
- Żadne z tych sprawdzeń nie zastępuje próby w domu. Po wysłaniu konfiguracji sprawdź, czy działa to, co Claude
  opisał.

**Klucz projektu.** Plik projektu (`.omp`) zawiera klucz zabezpieczający Twoją instalację. Narzędzia i Claude nie
wypisują go ani nie kopiują poza plik, a drugi przegląd dostaje tylko materiały bez klucza. Kopie pliku w `working/`
zawierają ten sam klucz, więc nie wysyłaj ich obcym osobom i nie publikuj w internecie. Pliki `.omp` są wyłączone
z repozytorium narzędzi.

**Co jest instalowane i gdzie.** Domyślnie wszystko, co narzędzia instalują lub pobierają (klon repozytorium,
program Lua), ląduje w Twoim folderze, w podfolderze `cluAiToolset`. Nie zmieniają zmiennej PATH ani profilu
powłoki. Poza folderem Claude zapisze tylko to, na co się zgodzisz, a o każdą rzecz zapyta osobno: kopię skilla
w folderze `.claude` Twojego konta i instalację programów w systemie (Homebrew, Java). Jeśli wolisz zainstalować
wszystko sam, w zwykły, systemowy sposób, zobacz „Instalację ręczną” niżej.

Te zabezpieczenia zmniejszają ryzyko, ale go nie usuwają. Zacznij od instalacji testowej, zachowuj poprzedni plik
projektu i po każdym wysłaniu konfiguracji sprawdzaj, czy wszystko działa.

## Dobrze wiedzieć

- **Zmiany w Object Managerze.** Jeśli od ostatniego pliku od Claude zmieniłeś coś w Object Managerze, zapisz
  projekt i powiedz o tym Claude. Inaczej nowy plik nie będzie zawierał Twoich zmian.
- **Log sterownika.** Gdy Claude musi zobaczyć, co robi sterownik, poprosi o wklejenie logu albo zaproponuje, że sam
  połączy się ze sterownikiem i odczyta jego log, i wyjaśni, na czym to polega. Zrobi to dopiero za Twoją zgodą
  i niczego na sterowniku nie zmieni. Jeśli w Object Managerze nie jest włączony poziom logowania, sterownik nie
  wysyła logu skryptów.
- **Czego Claude nie zrobi sam.** Nie doda nowych modułów ani obiektów (np. termostatu czy czujnika obecności) i nie
  usunie niczego z projektu – to robisz w Object Managerze według instrukcji od Claude. Na Twoją prośbę Claude sam
  zmieni nazwy sterowników, obiektów i skryptów oraz doda nowe timery.

## Dla Claude

Pierwsza wiadomość użytkownika przychodzi, zanim skill zostanie zainstalowany.

Wszystko, co instalujesz, trafia do folderu, w którym Cię uruchomiono (folder domowy). Nie zmieniaj PATH ani
profilu powłoki. Za zgodą użytkownika, pytając o każdą rzecz osobno, wolno Ci tylko dwie rzeczy poza tym folderem:
zapisać globalną kopię skilla w `~/.claude/skills` i zainstalować program w systemie (Homebrew, JDK, apt, winget).

Wykonaj po kolei:

1. Jeśli w folderze nie ma jeszcze podfolderu `cluAiToolset`, sklonuj do niego repozytorium
   (`git clone https://github.com/maciejs20/cluAiToolset cluAiToolset`). To jest wewnątrz folderu użytkownika, więc
   nie trzeba pytać.
2. Uruchom `python3 -I cluAiToolset/tools/setup.py --check` (w systemie Windows `py -3 -I ...`) i przekaż
   użytkownikowi, czego brakuje. `setup.py` sam szuka Object Managera w zwykłych miejscach (Program Files, Pulpit,
   Pobrane, Aplikacje) i używa jego Javy. Lua w systemie Windows i Linux (Debian, Ubuntu) pobierzesz do folderu
   `cluAiToolset/.local/lua/` poleceniem `setup.py --fetch-lua`. Za zgodą uruchom `setup.py` bez `--check`: zapisuje
   kopię skilla w `~/.claude/skills/grenton-clu` z wpisanymi ścieżkami narzędzi, Pythona i Object Managera. W macOS
   Homebrew bywa poza PATH; `setup.py` podaje pełną ścieżkę do `brew`. Gdy `python3` jest starszy niż 3.10 (macOS ma
   3.9), `setup.py` podaje ścieżkę nowszego Pythona; uruchamiaj nim wszystkie narzędzia.
3. Dalej postępuj według `skills/grenton-clu/SKILL.md`. Do użytkownika mów zwykłym językiem, bez poleceń.

## Instalacja ręczna (dla zaawansowanych)

Jeśli wolisz zainstalować wszystko sam, w zwykły, systemowy sposób, narzędzia też to obsługują. Sklonuj repozytorium
w dowolne miejsce, np. do `~/cluAiToolset`, i zainstaluj skilla poleceniem `python3 -I ~/cluAiToolset/tools/setup.py`
albo skopiuj `skills/grenton-clu` do `~/.claude/skills/`. Potrzebujesz Pythona 3.10 lub nowszego, Javy (JDK 11 lub
nowszy z kompilatorem albo Java dołączona do Object Managera) i Lua 5.3 (w macOS 5.4).

- Linux (Debian, Ubuntu): `sudo apt install lua5.3 default-jdk`.
- macOS: `brew install lua@5.4 openjdk python`. Homebrew instalujesz sam według instrukcji ze strony https://brew.sh.
- Windows: pobierz `lua-5.3.6_Win64_bin.zip` ze strony luabinaries.sourceforge.net, rozpakuj i dodaj folder do
  PATH (albo uruchom `py -3 -I tools\luatools.py --fetch`, które pobierze Lua do `cluAiToolset\.local\lua`).
  JDK 11 lub nowszy zainstaluj osobno (np. Eclipse Temurin) albo użyj Javy z Object Managera 1.14.

Narzędzia znajdują programy w tej kolejności: zmienne `CLUAI_LUA` i `CLUAI_LUAC` (pełne ścieżki do `lua` i `luac`),
folder `.local/lua` w katalogu narzędzi, potem PATH i znane miejsca (np. katalogi Homebrew). Object Managera podajesz
zmienną `OM_HOME` (albo opcją `--om-home`); `setup.py` bez niej szuka go sam. Zmienna `CLUAI_HOME` wskazuje katalog
narzędzi, gdy nie leży w folderze domowym jako `cluAiToolset`. Skill szuka narzędzi najpierw w podfolderze
`cluAiToolset` folderu, w którym uruchomiono Claude, potem w ścieżce zapisanej przez `setup.py`, na końcu w
`CLUAI_HOME`.

## Dla zaawansowanych

Dokumentacja techniczna dla Claude i dla osób rozwijających narzędzia jest w folderze `docs/` (po angielsku).
Reguły pracy Claude są w pliku `skills/grenton-clu/SKILL.md`, a lista zmian w pliku `CHANGELOG.md`.

## Licencja

MIT, zobacz plik `LICENSE`. Oprogramowanie jest dostarczane „tak jak jest”, bez gwarancji.
