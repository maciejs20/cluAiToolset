# cluAiToolset

Zmieniaj działanie swojego systemu SmartHome Grenton, rozmawiając z Claude. Mówisz zwykłymi słowami, co ma
działać inaczej, a Claude przygotowuje nowy plik projektu dla Object Managera. Ty go tylko otwierasz i wysyłasz
do sterowników.

Nie musisz programować ani wpisywać żadnych poleceń.

> **Uwaga.** Narzędzia zmieniają konfigurację sterowników Twojego systemu SmartHome Grenton. Błąd może wyłączyć
> światło, ogrzewanie czy rolety. Używasz ich na własną odpowiedzialność, bez żadnej gwarancji (licencja MIT). Jeśli
> możesz, zacznij od instalacji testowej, zachowuj poprzednie pliki projektu i sprawdzaj działanie po każdej
> wysyłce. To nie jest produkt firmy Grenton.

## Na start

1. Zainstaluj Claude Code: rozszerzenie do Visual Studio Code albo aplikację Claude na komputer.
2. Załóż na komputerze folder dla swojego systemu, np. `SmartHome Grenton`.
3. W Object Managerze zapisz swój projekt (Plik → Zapisz projekt jako…) i włóż plik `.omp` do tego folderu.
4. Otwórz ten folder w Claude Code i napisz:

   > Przygotuj ten folder do pracy z moim systemem SmartHome Grenton. Narzędzia są tu: https://github.com/maciejs20/cluAiToolset

Claude sam pobierze narzędzia i sprawdzi, czego brakuje na komputerze. Jeśli trzeba coś doinstalować, zapyta
o zgodę i zrobi to za Ciebie. Poza Twoim folderem nic nie zmieni ani nie zainstaluje bez Twojej zgody, o każdą
rzecz pyta osobno. Na komputerze musi być zainstalowany Object Manager (Claude korzysta z jego
generatora kodu) oraz Java i Python. Na Macu potrzebny jest też Homebrew (https://brew.sh): jego instalacja pyta
o hasło administratora, więc instalujesz go sam w Terminalu, według instrukcji ze strony. Resztę Claude instaluje
przez Homebrew za Twoją zgodą. Narzędzia są sprawdzone na Linuksie; na Windows i macOS jeszcze ich nie testowano.

## Jak to wygląda na co dzień

Piszesz do Claude, na przykład:

- „Termostat w salonie ma brać średnią z dwóch czujników temperatury.”
- „Wczoraj około 21:30 światło przed domem się nie zapaliło, sprawdź dlaczego.”
- „Gdy otwieram bramę garażową, światło w garażu ma mignąć.”

Claude:

- zadaje pytania, gdy czegoś nie wie – zawsze jedno naraz, z gotowymi odpowiedziami do kliknięcia;
- sprawdza swoją pracę na komputerze, zanim cokolwiek Ci odda;
- zapisuje w folderze nowy plik projektu z kolejnym numerem wersji, np. `projekt-2.2.1.omp`, w podfolderze
  `working/<projekt>/` (osobny dla każdego projektu, np. `working/projekt/` dla instalacji produkcyjnej
  i `working/test/` dla instalacji testowej), a w `working/<projekt>/CHANGELOG.md` krótką instrukcję. Poza
  `working/` niczego nie zmienia.

Ty:

1. otwierasz nowy plik w Object Managerze (Plik → Otwórz projekt),
2. robisz to, o co prosi instrukcja (czasem dodanie obiektu w Object Managerze – Claude opisze, gdzie kliknąć),
3. wysyłasz konfigurację do sterowników (przycisk „Wyślij wszystko”),
4. mówisz Claude, czy działa.

Claude nigdy nie zmienia Twojego pliku projektu: każda zmiana to nowy plik, a poprzednie zostają, więc zawsze możesz
wrócić do starszej wersji. Po wysłaniu sterownik zapisuje w swoim logu numer wersji, więc wiadomo, co na nim działa.

## Dobrze wiedzieć

- **Zmiany w Object Managerze.** Jeśli coś zmieniłeś w Object Managerze od ostatniego pliku od Claude, zapisz projekt
  i powiedz o tym Claude. Inaczej nowy plik nie miałby Twoich zmian.
- **Właściwy projekt.** Przy każdym nowym pliku Claude podaje listę sterowników z numerami seryjnymi i adresami IP.
  Jeśli Object Manager pokazuje inne numery, proponuje przypisać znalezione sterowniki do innych albo pyta o klucz,
  kliknij „Anuluj”: otwarty jest inny projekt (np. produkcyjny zamiast testowego).
- **Log sterownika.** Gdy Claude musi zobaczyć, co robi sterownik, poprosi o wklejenie logu albo zaproponuje, że
  sam podłączy się do logu sterownika, i wyjaśni, co to oznacza. Podłączy się dopiero po Twojej zgodzie i niczego na
  sterowniku nie zmienia. Bez włączonego w Object Managerze poziomu logowania sterownik nie wysyła logu skryptów.
- **Twoje dane.** Plik projektu zawiera klucz zabezpieczający Twoją instalację. Nie wysyłaj go obcym i nie wrzucaj
  do internetu.
- **Czego Claude nie zrobi sam.** Nowych modułów i obiektów (np. termostat, czujnik obecności) oraz usuwania
  czegokolwiek z projektu – to robisz w Object Managerze według instrukcji od Claude. Zmianę nazw sterowników,
  obiektów i skryptów oraz nowe timery Claude zrobi sam, gdy o to poprosisz.

## Dla Claude

Pierwsza wiadomość użytkownika przychodzi, zanim skill jest zainstalowany. Wykonaj po kolei:

Poza folderem, w którym Cię uruchomiono, nie zmieniaj niczego bez wyraźnej zgody użytkownika. Pytaj osobno
o każdą rzecz (klon repozytorium, kopia skilla, każda instalacja programu, zmiana PATH), mówiąc, co i gdzie powstanie.

1. Za zgodą sklonuj to repozytorium w stałe miejsce poza folderem użytkownika (np. `~/cluAiToolset`), jeśli go
   jeszcze nie ma. Nie klonuj go do folderu użytkownika.
2. Uruchom `python3 -I tools/setup.py --check` (na Windows `py -3 -I tools/setup.py --check`) i powiedz, czego
   brakuje. Za zgodą uruchom `setup.py` bez `--check`: instaluje kopię skilla w `~/.claude/skills/grenton-clu`
   z wpisaną ścieżką narzędzi. Na macOS Homebrew bywa poza PATH; `setup.py` podaje pełną ścieżkę do `brew`.
   Gdy `python3` jest starszy niż 3.10 (macOS ma 3.9), `setup.py` podaje ścieżkę nowszego Pythona; uruchamiaj
   narzędzia nim.
3. Dalej postępuj według `skills/grenton-clu/SKILL.md`. Użytkownikowi mów zwykłym językiem, bez poleceń.

## Dla zaawansowanych

Dokumentacja techniczna dla Claude i dla osób rozwijających narzędzia jest w katalogu `docs/` (po angielsku),
reguły pracy Claude w `skills/grenton-clu/SKILL.md`, lista zmian w `CHANGELOG.md`.

## Licencja

MIT, zobacz plik `LICENSE`. Oprogramowanie dostarczane jest „tak jak jest”, bez gwarancji.
