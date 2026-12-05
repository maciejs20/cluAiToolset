# cluAiToolset

Zmieniaj działanie swojego systemu SmartHome Grenton, rozmawiając z Claude. Mówisz zwykłymi słowami, co ma
działać inaczej, a Claude przygotowuje nowy plik projektu dla Object Managera. Ty tylko otwierasz ten plik
i wysyłasz konfigurację do sterowników.

Nie musisz programować ani wpisywać żadnych poleceń.

> **Uwaga.** Narzędzia zmieniają konfigurację sterowników Twojego systemu SmartHome Grenton. Błąd może wyłączyć
> światło, ogrzewanie albo rolety. Korzystasz z nich na własną odpowiedzialność, bez żadnej gwarancji (licencja MIT).
> Jeśli możesz, zacznij od instalacji testowej, zachowuj poprzednie pliki projektu i po każdym wysłaniu konfiguracji
> sprawdzaj, czy wszystko działa. To nie jest produkt firmy Grenton.

## Na start

1. Zainstaluj Claude Code: rozszerzenie do Visual Studio Code albo aplikację Claude na komputer.
2. Utwórz na komputerze folder dla swojego systemu, np. `SmartHome Grenton`.
3. W Object Managerze zapisz swój projekt w tym folderze (Plik → Zapisz projekt jako…).
4. Otwórz ten folder w Claude Code i napisz:

   > Przygotuj ten folder do pracy z moim systemem SmartHome Grenton. Narzędzia są tu: https://github.com/maciejs20/cluAiToolset

Claude sam pobierze narzędzia i sprawdzi, czego brakuje na komputerze. Jeśli trzeba coś doinstalować, zapyta
o zgodę i zrobi to za Ciebie. Poza Twoim folderem niczego nie zmieni ani nie zainstaluje bez Twojej zgody, a o każdą
rzecz zapyta osobno.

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

## Dobrze wiedzieć

- **Zmiany w Object Managerze.** Jeśli od ostatniego pliku od Claude zmieniłeś coś w Object Managerze, zapisz
  projekt i powiedz o tym Claude. Inaczej nowy plik nie będzie zawierał Twoich zmian.
- **Właściwy projekt.** Przy każdym nowym pliku Claude podaje listę sterowników z numerami seryjnymi i adresami IP.
  Jeśli Object Manager pokazuje inne numery, proponuje przypisać znalezione sterowniki do innych albo pyta
  o klucz, kliknij „Anuluj”. Oznacza to, że otwarty jest inny projekt (np. produkcyjny zamiast testowego).
- **Log sterownika.** Gdy Claude musi zobaczyć, co robi sterownik, poprosi o wklejenie logu albo zaproponuje, że sam
  połączy się ze sterownikiem i odczyta jego log, i wyjaśni, na czym to polega. Połączy się ze sterownikiem dopiero za Twoją zgodą
  i niczego na nim nie zmieni. Jeśli w Object Managerze nie jest włączony poziom logowania, sterownik nie wysyła logu
  skryptów.
- **Twoje dane.** Plik projektu zawiera klucz zabezpieczający Twoją instalację. Nie wysyłaj go obcym osobom i nie
  publikuj w internecie.
- **Czego Claude nie zrobi sam.** Nie doda nowych modułów ani obiektów (np. termostatu czy czujnika obecności) i nie
  usunie niczego z projektu – to robisz w Object Managerze według instrukcji od Claude. Na Twoją prośbę Claude sam
  zmieni nazwy sterowników, obiektów i skryptów oraz doda nowe timery.

## Dla Claude

Pierwsza wiadomość użytkownika przychodzi, zanim skill zostanie zainstalowany.

Poza folderem, w którym Cię uruchomiono, nie zmieniaj niczego bez wyraźnej zgody użytkownika. O każdą rzecz (klon
repozytorium, kopia skilla, każda instalacja programu, zmiana PATH) pytaj osobno i mów, co powstanie i gdzie.

Wykonaj po kolei:

1. Jeśli repozytorium nie jest jeszcze sklonowane, za zgodą sklonuj je do stałego miejsca poza folderem
   użytkownika (np. `~/cluAiToolset`). Nie klonuj go do folderu użytkownika.
2. Uruchom `python3 -I tools/setup.py --check` (w systemie Windows `py -3 -I tools/setup.py --check`) i przekaż
   użytkownikowi, czego brakuje. Za zgodą uruchom `setup.py` bez `--check`: instaluje on kopię skilla
   w `~/.claude/skills/grenton-clu` z wpisaną ścieżką narzędzi. W macOS Homebrew bywa poza PATH; `setup.py` podaje
   pełną ścieżkę do `brew`. Gdy `python3` jest starszy niż 3.10 (macOS ma 3.9), `setup.py` podaje ścieżkę nowszego
   Pythona; uruchamiaj nim wszystkie narzędzia.
3. Dalej postępuj według `skills/grenton-clu/SKILL.md`. Do użytkownika mów zwykłym językiem, bez poleceń.

## Dla zaawansowanych

Dokumentacja techniczna dla Claude i dla osób rozwijających narzędzia jest w folderze `docs/` (po angielsku).
Reguły pracy Claude są w pliku `skills/grenton-clu/SKILL.md`, a lista zmian w pliku `CHANGELOG.md`.

## Licencja

MIT, zobacz plik `LICENSE`. Oprogramowanie jest dostarczane „tak jak jest”, bez gwarancji.
