# Agent SQL do konwersacyjnej analizy danych - dokumentacja wstępna

**Przedmiot:** Przetwarzanie Języka Naturalnego  
**Skład zespołu:** Grzegorz Aronowski, Karol Łukasik  
**Język implementacji:** Python  
**Data złożenia:** 24.11.2026 r.  

## 1. Definicja problemu

Dane ustrukturyzowane przechowywane w relacyjnych bazach danych stanowią podstawowe źródło wiedzy w większości organizacji, jednak dostęp do nich wymaga znajomości języka SQL oraz schematu bazy. Dla osób nietechnicznych (analitycy biznesowi, menedżerowie) jest to istotna bariera. Zadanie przekładania pytań w języku naturalnym na zapytania SQL (ang. *text-to-SQL*, *NL2SQL*) jest problemem semantycznego parsowania [1], [2], a pojawienie się dużych modeli językowych (LLM) pozwoliło osiągnąć w nim znaczący postęp [1].

Samo jednorazowe tłumaczenie pytania na zapytanie SQL jest jednak niewystarczające w zastosowaniach praktycznych. Użytkownik zwykle prowadzi *dialog* z danymi: dopytuje, doprecyzowuje, odwołuje się do poprzednich odpowiedzi („a w poprzednim kwartale?”, „pokaż tylko top 5”). Wygenerowane zapytania mogą być błędne składniowo (np. nieistniejąca kolumna), błędne semantycznie (poprawne zapytanie, które odpowiada na inne pytanie) albo zwracać puste lub nieoczekiwane wyniki. Potrzebny jest więc system o charakterze **agenta**, który potrafi planować kroki, korzystać z narzędzi (np. podgląd schematu, wykonanie zapytania), weryfikować wyniki i poprawiać własne błędy.

**Cel projektu:** zaprojektowanie i implementacja konwersacyjnego agenta SQL w języku Python, który na podstawie pytań w języku naturalnym generuje i wykonuje zapytania SQL na wybranej bazie danych oraz formułuje odpowiedź w języku naturalnym, a następnie eksperymentalna ocena jego skuteczności.

**Zakres prac (zgodnie z tematem projektu):**

* projekt architektury i implementacja konwersacyjnego agenta SQL z mechanizmem planowania **ReAct** [3],
* integracja systemu z relacyjną bazą danych (SQLite),
* porównanie skuteczności dwóch modeli LLM (*self-hosted* oraz dostępnego przez API) w generowaniu zapytań SQL i odpowiedzi,
* zaplanowanie i przeprowadzenie ewaluacji na wybranych danych ustrukturyzowanych,
* zbadanie zdolności systemu do samokorekty błędnych zapytań na podstawie weryfikacji wyników [4].

**Założenia i ograniczenia:** system działa w trybie tylko do odczytu (wyłącznie zapytania `SELECT`, blokada operacji modyfikujących dane takich jak `DROP`, `DELETE`, `UPDATE`), obsługuje jedną bazę danych w trakcie sesji, a język zapytań to angielski (zgodnie z wykorzystywanymi zbiorami benchmarkowymi) oraz polski w interakcji z użytkownikiem.

## 2. Studia literaturowe

### 2.1. Text-to-SQL - od reguł do dużych modeli językowych

Przegląd literatury autorstwa Honga i in. [1] systematyzuje rozwój metod *text-to-SQL*, wskazując przejście od wczesnych systemów opartych na ręcznie tworzonych regułach i szablonach, przez architektury głębokich sieci neuronowych i dostrajane modele językowe (PLM), aż do współczesnych podejść wykorzystujących duże modele językowe (LLM). W obrębie rozwiązań opartych na LLM wyróżnia się dwa główne paradygmaty: *in-context learning*, w którym zamrożony model sterowany jest za pomocą promptu, oraz dostrajanie (*fine-tuning*) wag modelu na danych *text-to-SQL* [1]. Autorzy przeglądu podkreślają, że podejście oparte na promptach stanowi obecnie główny nurt badań ze względu na brak konieczności kosztownego trenowania i łatwą adaptację do nowych baz danych [1]. Ten paradygmat przyjmujemy również w naszym projekcie.

W ramach *in-context learning* opisano szereg technik, które przegląd [1] porządkuje w kilka grup: dekompozycję zadania na etapy, optymalizację promptu (m.in. dobór przykładów *few-shot*), poprawę rozumowania modelu oraz udoskonalanie zapytań na podstawie wyników ich wykonania. Przykładem dekompozycji jest DIN-SQL, który dzieli proces na cztery etapy: łączenie schematu (*schema linking*), klasyfikację trudności, generowanie zapytania i samokorektę [5]. *Schema linking* polega na powiązaniu fragmentów pytania z odpowiednimi tabelami i kolumnami bazy danych [5].

### 2.2. Benchmarki i metryki

Metody *text-to-SQL* ocenia się na standardowych zbiorach danych. Spider to duży, ręcznie anotowany zbiór pytań i zapytań SQL dla wielu baz o różnych schematach, który wymusza generalizację na nowe schematy [2]. BIRD zwiększa trudność: zawiera duże, rzeczywiste bazy danych zawierające nieustandaryzowane wartości i braki danych, wymaga wiedzy zewnętrznej i uwzględnia efektywność wykonania zapytań [6]. Dla naszego projektu istotne są także zbiory konwersacyjne, takie jak SParC i CoSQL, w których pytania tworzą wieloturowy dialog [1].

Popularnymi metrykami są *exact set match* (porównanie struktury zapytania) oraz *execution accuracy* (zgodność wyników wykonania zapytania wzorcowego i wygenerowanego) [2]. Jak zauważa przegląd [1], w najnowszych pracach dominują metryki oparte na wykonaniu zapytań. *Exact match* jest zbyt restrykcyjna, ponieważ równoważne zapytania mogą mieć różną postać, dlatego w projekcie jako główną metrykę przyjmiemy *execution accuracy*, uzupełnioną o miary opisane w punkcie 3.4.

### 2.3. Agenci LLM z planowaniem i użyciem narzędzi

Generowanie zapytania w jednym kroku często nie wystarcza przy złożonych schematach, dlatego rozwijane są podejścia agentowe. **ReAct** łączy rozumowanie (ang. *reasoning*) z działaniem (ang. *acting*): model naprzemiennie generuje „myśl” i wywołuje narzędzie, a obserwacja z narzędzia jest wykorzystywana w kolejnym kroku [3]. W kontekście agenta SQL narzędziami są m.in. lista tabel, opis schematu, podgląd przykładowych wierszy czy wykonanie zapytania. W zadaniu *text-to-SQL* przegląd [1] wskazuje również najnowsze systemy agentowe, takie jak Spider-Agent i ReFoRCE, w których model iteracyjnie planuje kolejne działania w oparciu o stan bazy danych.

### 2.4. Samokorekta błędnych zapytań

Kolejna grupa metod wykorzystuje informację zwrotną z silnika bazodanowego. Self-Debugging uczy model analizować własne zapytanie na podstawie wyniku jego wykonania (w tym komunikatów o błędach), co w zadaniu *text-to-SQL* poprawia skuteczność bez dodatkowego trenowania [4]. Przegląd [1] opisuje takie podejścia jako udoskonalanie zapytań na podstawie wykonania (*execution refinement*), a w DIN-SQL jednym z etapów jest moduł samokorekty [5]. W naszym projekcie wykorzystamy analogiczną ideę: komunikat błędu bazy danych, pusty wynik lub niespójność wyniku z pytaniem stanowią obserwację, na którą agent reaguje poprawieniem zapytania.

### 2.5. Wnioski z przeglądu literatury i odniesienie do projektu

Z przeglądu literatury wynikają cztery główne wnioski. Po pierwsze, podejście oparte na promptach i gotowych LLM jest głównym nurtem *text-to-SQL*, ale jego skuteczność zależy od konstrukcji promptu i reprezentacji schematu [1]. Po drugie, dekompozycja zadania i iteracyjne planowanie pomagają przy złożonych pytaniach [3], [5]. Po trzecie, informacja zwrotna z wykonania zapytania pozwala naprawiać część błędów składniowych i logicznych [4]. Po czwarte, realistyczne bazy danych i złożone przepływy pracy nadal stanowią wyzwanie - jak wskazuje przegląd [1], skuteczność nawet najlepszych modeli na wymagających benchmarkach pokroju Spider 2.0 jest wielokrotnie niższa niż na klasycznych zbiorach akademickich. Przegląd zwraca też uwagę na koszt obliczeniowy systemów agentowych i ryzyko wycieku danych przy korzystaniu z zewnętrznych API [1], co uzasadnia porównanie modeli *self-hosted* i API w naszym projekcie.

## 3. Opis rozwiązania

### 3.1. Architektura systemu

System składa się z następujących komponentów:

1. **Interfejs konwersacyjny** - przyjmuje pytania użytkownika i prezentuje odpowiedzi (aplikacja webowa w Streamlit prezentująca odpowiedź końcową, wygenerowany kod SQL oraz kroki rozumowania agenta).
2. **Moduł zarządzania dialogiem** - przechowuje pamięć krótkoterminową rozmowy i rozwiązuje odwołania do poprzednich tur (np. przez przeformułowanie pytania do postaci samodzielnej).
3. **Moduł wiedzy o schemacie (Schema Inspector)** - pobiera metadane o tabelach, kolumnach, typach danych, kluczach obcych oraz przykładowych wierszach, przygotowując zwięzłą reprezentację tekstową kontekstu bazy.
4. **Rdzeń agenta (pętla ReAct)** - LLM działający w pętli *Myśl → Akcja → Obserwacja* [3]. W każdej iteracji model na podstawie pytania, historii dialogu i dotychczasowych obserwacji generuje krótkie rozumowanie i wybiera jedną akcję: wywołanie narzędzia albo udzielenie odpowiedzi końcowej.
5. **Narzędzia agenta** - `list_tables`, `describe_table`, `sample_rows`, `run_sql` (tylko zapytania `SELECT`, z limitem wierszy i czasu wykonania) oraz akcja kończąca `final_answer`. Każde narzędzie zwraca wynik w postaci tekstowej obserwacji.
6. **Kontrola pętli i zabezpieczenia** - walidacja bezpieczeństwa zapytań (tryb *read-only*, blokada `DROP`, `DELETE`, `UPDATE`), limit liczby iteracji M, wykrywanie powtarzania tej samej akcji oraz przekazywanie błędów narzędzi do agenta jako obserwacji.
7. **Samokorekta wbudowana w pętlę (Self-Correction)** - komunikat błędu bazy danych, pusty wynik lub niespójność wyniku z pytaniem trafiają do kontekstu jako obserwacja, a model w kolejnej myśli poprawia zapytanie [4]. Ponieważ pusty rezultat (0 wierszy) nie generuje wyjątku silnika SQL, w instrukcji systemowej jest on traktowany jako sygnał ostrzegawczy wymuszający weryfikację wartości w kolumnach (np. przez wywołanie `sample_rows` w celu sprawdzenia formatu zapisu lub wielkości liter).
8. **Generator odpowiedzi** - akcja `final_answer` interpretuje surowe wyniki z bazy i zwraca odpowiedź w języku naturalnym wraz z użytym zapytaniem SQL.
9. **Warstwa abstrakcji nad modelami LLM** - wspólny interfejs dla modeli *self-hosted* i API, umożliwiający podmianę modelu bez zmian w reszcie systemu.
10. **Moduł ewaluacji** - uruchamia agenta na zbiorze pytań testowych i liczy metryki.

### 3.2. Algorytm działania agenta

Przebieg obsługi jednego pytania w pętli ReAct:

1. Przeformułuj pytanie do postaci samodzielnej z uwzględnieniem historii dialogu.
2. Zbuduj początkowy kontekst: instrukcja systemowa z opisem narzędzi i formatu *Myśl / Akcja*, zwięzła reprezentacja schematu oraz pytanie.
3. Wykonuj pętlę ReAct (maksymalnie M iteracji):
   * model generuje *Myśl* i jedną *Akcję* (wywołanie narzędzia lub `final_answer`),
   * system parsuje akcję, waliduje ją (dla `run_sql` – tylko `SELECT`) i wykonuje narzędzie,
   * wynik zostaje dopisany do kontekstu jako *Obserwacja*,
   * pętla kończy się po akcji `final_answer` albo po osiągnięciu limitu M.
4. Samokorekta zachodzi w ramach tej samej pętli: gdy obserwacją jest błąd wykonania, pusty wynik (wymuszający sprawdzenie formatu danych w rekordach przez `sample_rows`) albo rezultat niezgodny z pytaniem, model w kolejnej myśli analizuje przyczynę i generuje poprawione zapytanie.
5. Jeśli limit M zostanie wyczerpany bez poprawnego wyniku, agent zwraca informację o niepowodzeniu wraz z ostatnią próbą, zamiast zgadywać odpowiedź.
6. Przekaż odpowiedź w języku naturalnym użytkownikowi i zaktualizuj historię dialogu.

### 3.3. Porównywane modele LLM

Zaplanowane jest porównanie dwóch modeli w identycznych warunkach (ten sam prompt, schemat, zbiór testowy i parametry generowania):
* **Model 1 (*self-hosted*):** **Qwen2.5-Coder-7B** uruchamiany lokalnie za pośrednictwem środowiska **Ollama**.
* **Model 2 (API):** **Gemini 2.5 Flash** udostępniany przez **Google AI Studio API**.

Dobór ten pozwala zestawić otwarty model wyspecjalizowany w generowaniu kodu z komercyjnym modelem ogólnego przeznaczenia pod kątem skuteczności, czasu odpowiedzi oraz prywatności danych.

### 3.4. Plan ewaluacji

* **Dane:** wielotabelowe relacyjne bazy danych SQLite z podzbiorów walidacyjnych (*dev*) benchmarków **Spider** [2] oraz **BIRD** [6] (zawierające pytania wraz z referencyjnymi zapytaniami SQL o różnym stopniu trudności: proste filtrowanie i agregacja, wielokrotne złączenia `JOIN` z grupowaniem `GROUP BY`/`HAVING` oraz podzapytania zagnieżdżone), uzupełnione o wybrane sesje dialogowe ze zbioru **SParC** (opartego na tych samych bazach co Spider) w celu weryfikacji obsługi kontekstu konwersacji.
* **Metryki:**
  * **Execution Accuracy (EX)** - główna metryka funkcjonalna określająca odsetek pytań, dla których wynik wykonania wygenerowanego zapytania jest identyczny z wynikiem zapytania referencyjnego,
  * **Valid SQL Rate** - odsetek zapytań poprawnych składniowo, które wykonały się bez błędu silnika bazy danych,
  * **Recovery Rate (skuteczność Self-Correction)** - odsetek zapytań, które w pierwszej próbie zakończyły się błędem lub pustym wynikiem, ale zostały skutecznie naprawione w kolejnych iteracjach pętli,
  * **Wydajność i koszt** - średnia liczba iteracji agenta na pytanie, czas odpowiedzi (*Latency*) oraz zużycie tokenów,
  * **Jakość odpowiedzi w języku naturalnym** - ocena na wybranej próbce pod kątem zgodności opisu tekstowego z tabelą wyników.
* **Analiza błędów:** klasyfikacja typowych błędów (zły schemat, błędne złączenia, błędna agregacja, błąd semantyczny) i porównanie wyników z wartościami podawanymi w literaturze [1], [5], [6].

## 4. Implementacja (planowane technologie)

| Obszar | Planowane rozwiązanie |
| :--- | :--- |
| Język programowania | Python 3.11+ |
| Baza danych | SQLite (bazy benchmarkowe Spider i BIRD) |
| Dostęp do bazy | SQLAlchemy (inspekcja schematu, wykonywanie zapytań w trybie tylko do odczytu) |
| Orkiestracja agenta | LangGraph / własna implementacja pętli ReAct w Pythonie |
| Modele self-hosted | Ollama (Qwen2.5-Coder-7B) |
| Modele przez API | Google AI Studio API (Gemini 2.5 Flash) |
| Interfejs użytkownika | Streamlit |
| Ewaluacja i analiza wyników | pandas, własny skrypt ewaluacyjny (*Execution Accuracy*), matplotlib |
| Testy i jakość kodu | pytest |
| Zarządzanie projektem | Git, plik `requirements.txt` / środowisko wirtualne |

## 5. Literatura

[1] Z. Hong, Z. Yuan, Q. Zhang, H. Chen, J. Dong, F. Huang, X. Huang, *Next-Generation Database Interfaces: A Survey of LLM-based Text-to-SQL*, arXiv:2406.08426, 2024 (wersja 8, 2025).

[2] T. Yu, R. Zhang, K. Yang i in., *Spider: A Large-Scale Human-Labeled Dataset for Complex and Cross-Domain Semantic Parsing and Text-to-SQL Task*, EMNLP 2018.

[3] S. Yao, J. Zhao, D. Yu i in., *ReAct: Synergizing Reasoning and Acting in Language Models*, ICLR 2023, arXiv:2210.03629.

[4] X. Chen, M. Lin, N. Schärli, D. Zhou, *Teaching Large Language Models to Self-Debug*, ICLR 2024, arXiv:2304.05128.

[5] M. Pourreza, D. Rafiei, *DIN-SQL: Decomposed In-Context Learning of Text-to-SQL with Self-Correction*, NeurIPS 2023, arXiv:2304.11015.

[6] J. Li, B. Hui, G. Qu i in., *Can LLM Already Serve as A Database Interface? A BIg Bench for Large-Scale Database Grounded Text-to-SQLs*, NeurIPS 2023, arXiv:2305.03111.