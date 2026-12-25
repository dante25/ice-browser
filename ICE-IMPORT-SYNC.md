# Ice · Uvoz i izvorni Chromium Sync

Osnova je dante25/ice-browser, grana android/ui-cleanup-log-export, commit c28035309381b24a3cc10dbbb2e2b321d75b07c8. Izvorni Chromium je 156.0.8078.79. Uključene su izmjene uvoza za redovni build i zasebne skripte za eksperimentalni build. Nijedan od ovih testova ne dokazuje pristup Googleovom serveru.

## Sačuvani Video Sniffer

Linux izdanje sadrži verziju 1.7.0 iz lokalnog commita 05819adde0201261750eb274375e487e0656c5bc. Provjerena su sva 22 izvorna fajla prema instaliranom dodatku i stvarno aktivnom pomoćnom programu. Neaktivni sites.js iz ranije grane ostaje za stare testove. Zasebna arhiva Video-Sniffer-1.7.0.zip uključuje i originalnu instaliranu kopiju tog fajla te stariju instaliranu skriptu u mapi installed-originals. Za rad koristi mapu video-sniffer.

Android generiše vlastitu kopiju iz istog izvora. Izostavlja lokalni pomoćni program za Linux. Provjereno je 20 resursa dodatka, uključujući rezervni način preuzimanja običnog fajla i HLS toka. Spajanje koje zahtijeva nedostupni offscreen API prikazuje obavijest o ograničenju. Nije testirano na fizičkom telefonu.

## Uvoz

Na Linuxu otvori **Uvoz iz drugog browsera**, odaberi profil, vrste podataka i potvrdi ponovno pokretanje. Sačuvaj rad prije potvrde. Firefox podržava oznake i historiju. Za Chrome i ostale Chromium browsere dostupnost zavisi od fajlova u profilu. Lozinke i dozvole stranica zahtijevaju izričit izbor. Kod uvoza lozinki pristup izvornoj bazi zavisi od lokalnog upravitelja ključeva.

Uz izdanje 156.0.8078.79-19 može se koristiti zasebni Linux instalacijski fajl. Prvo zatvori Ice. Iz mape u kojoj je instalacijski fajl izvrši sljedeće naredbe.

```bash
python3 -I Ice-Uvoz-Linux.py --check
sudo python3 -I Ice-Uvoz-Linux.py --install
```

Za povratak na originalne fajlove koristi `sudo python3 -I Ice-Uvoz-Linux.py --restore`. Instalacijski fajl provjerava verziju i sadržaj sva tri ciljana fajla prije izmjena. Vraćanje fajlova ne poništava već obavljen uvoz. Nadogradnja paketa može prepisati ove izmjene.

Android dodatak prima HTML izvoz web oznaka, prikazuje pregled i preskače ponovljene adrese unutar mape. Prekid dopušta nastavak. Android izdanje zahtijeva novi APK. Mobilni test koristio je izdvojeni Chromium s emuliranim bookmarks API-jem na 320 px.

## Eksperimentalna priprema za Google Chrome Sync

Službeni [Chromiumov kod](https://chromium.googlesource.com/chromium/src/+/refs/tags/156.0.8078.79/components/sync/base/sync_util.h) sadrži adrese za Sync. Poseban build zadržava izvorne module za prijavu, Sync i GCM i izuzima te putanje iz zamjene domena. Vraćaju se i neke druge Google funkcije jer su grupisane u istim zakrpama. Android uključuje šire Play Services/Firebase zavisnosti i dozvole za račune. Provjeriti promjene dozvola i mrežni saobraćaj prije distribucije.

[Google ograničava pristup](https://www.chromium.org/developers/how-tos/api-keys/) prijavi u preglednik i Chrome Syncu. Potreban je odobren klijent i račun. Obična Gmail prijava to ne garantuje. Ova kopija nema ključeve, tokene, kolačiće ni profil iz službenog Chromea. Skripte ne uključuju komercijalne Chrome binarne fajlove. Ne pokreći eksperimentalni build na glavnom profilu.

Za Linux iz korijena izvora pokreni pripremu. Standardni build ostaje odvojen. Za kasniju kompilaciju u okruženju sa svim zavisnostima postoji i opcija `all`.

```bash
bash core-build/native-sync.sh setup
```

Za Android koristi novi checkout, jednom primijeni Ice overlay, pa pripremi zasebnu kopiju za kompilaciju.

```bash
git clone --depth 1 --branch 156.0.8078.79-1 https://github.com/ungoogled-software/ungoogled-chromium-android.git ../ice-upstream
bash android/overlay/apply.sh ../ice-upstream
python3 android/tools/native-build.py ../ice-upstream --output ../ice-android-native
```

## Šta još treba za prijavu

Linux skripta podržava setup, prep, part, all, verify i package. Za kompilaciju treba pripremiti okruženje prema core-build/README.md. Provjera čita sedam izvornih fajlova te nakon kompilacije očekuje uključen DICE i tri binarna izlaza. Testovi zastavica koriste sintetičke izlaze. Google mora odobriti odgovarajući OAuth klijent i račun za pristup Chrome Syncu. Klijentske podatke ne stavljati u repozitorij ni u logove.

Na Androidu Chromium se bez stvarne implementacije vraća na NullAccountManagerDelegate koji daje praznu listu računa. Opcija --provider uz native-build.py podržava zasebnu Java implementaciju IceAccountManagerDelegate iz paketa org.chromium.components.signin koja implementira AccountManagerDelegate. Potrebna je odobrena integracija za identitet aplikacije Ice. Ta implementacija nije uključena. Test provjerava povezivanje izvora s pravilima kompilacije bez prijave. Na telefonu obavezno provjeriti odabir računa, privolu, odjavu i opoziv pristupa.

## GitHub Actions

Oba workflowa nude opciju native_sync pri ručnom pokretanju ako su dostupni na zadanoj grani. Zadana vrijednost je false. Redovna izdanja nastavljaju koristiti staru pripremu. Eksperimentalni Android workflow ne koristi produkcijski ključ za potpisivanje i služi za provjeru kompilacije. Za novi eksperiment ostaviti source_run_id prazan. Linux koristi zasebnu radnu mapu i paket dist/native-sync. U ovoj provjeri nisu pokretani udaljeni poslovi. Uobičajena imena paketa mogu dovesti do zamjene redovnog izdanja pa za testiranje koristiti odvojen uređaj ili virtualni računar.

## Provjere

Za dva testa pripreme koristi čist, neizmijenjen checkout ungoogled-chromium verzije 156.0.8078.79-1. Drugi argument testa za Android je taj isti checkout. Linux integracijski test koristi lokalno instaliran Ice i privremene profile.

```bash
git clone --depth 1 --branch 156.0.8078.79-1 https://github.com/ungoogled-software/ungoogled-chromium.git ../ice-uc
python3 core-build/test/test-import.py
node core-build/test/test-uvoz.mjs
python3 core-build/test/test-native-sync.py ../ice-uc
python3 android/tools/test-native-sync.py ../ice-upstream ../ice-uc
python3 android/tools/test-sniffer-assets.py ../ice-upstream/ice-files
# Za ove dvije provjere potreban je i izvorni Chromium 156.0.8078.79
python3 core-build/test/test-linux-sync.py ../chromium/src
python3 android/tools/test-provider.py ../ice-upstream ../chromium/src
```

Prošlo je pet izolovanih testova uvoza i 16 integracijskih provjera. Priprema obje platforme prošla je provjere izbora zakrpa. Na 35 Chromium fajlova s preklapanjem provjerena je primjena 47 dijelova zakrpa. Kompletan build, prijava, odabir tipova podataka i razmjena između dva uređaja ostaju neprovjereni. Za završni test koristiti namjenski Google testni račun i dva nova profila. Provjeriti dodavanje, izmjenu i brisanje oznaka, historiju, udaljene kartice i postavke u oba smjera. Lozinke ostaviti upravitelju lozinki.
