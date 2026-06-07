# /// script
# requires-python = ">=3.11"
# ///
"""Reassign realistic, UNIQUE, country-appropriate names to anonymized rows.

The LLM collapses to a few attractor names ("Eleanor Vance" x230). This pass
replaces each row's fake name with a globally-unique name drawn from
region-matched pools, and rewrites in-text references (research_summary, bio,
excerpts) that used the old fake name.
"""
from __future__ import annotations
import json, random, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "anon" / "anon_data.json"
SRC = ROOT / "filter" / "site" / "data.json"
random.seed(42)

# --- region name pools (first names mixed gender; surnames) ---
POOLS = {
"anglo": (
 "James Oliver Harry Jack George William Thomas Charlie Henry Leo Alfie Joseph Samuel Daniel Edward Benjamin Lucas Nathan Adam Ryan Olivia Amelia Isla Ava Emily Sophie Grace Lily Freya Charlotte Hannah Chloe Ella Megan Lucy Alice Phoebe Daisy Rosie Eleanor Naomi Rachel Laura Sarah Hannah Claire Victoria Beatrice Maya Nadia".split(),
 "Smith Jones Taylor Brown Williams Wilson Davies Evans Thomas Roberts Walker Wright Thompson Hughes Green Hall Wood Harris Clarke Jackson Wood Turner Hill Moore Clark Baker Cooper Ward Morris Cox Bell Bailey Collins Murphy Gray Foster Marsh Ellis Chapman Webb Holmes Reid Barnes Pearce Doyle Fletcher Hart Nash Quinn Reeves".split()),
"american": (
 "Michael David John Robert Chris Matthew Andrew Joshua Tyler Brandon Aaron Justin Kevin Eric Sean Jordan Cody Trevor Derek Marcus Jennifer Jessica Ashley Amanda Brittany Megan Lauren Stephanie Nicole Rachel Heather Danielle Kayla Hailey Morgan Taylor Sydney Paige Brooke Alexis Aaliyah Imani Destiny Jasmine Andre Malik Darnell Xavier Devon".split(),
 "Johnson Williams Miller Davis Garcia Rodriguez Martinez Anderson Thomas Jackson White Harris Martin Thompson Robinson Lewis Lee Walker Young Allen King Wright Scott Hill Green Adams Baker Nelson Carter Mitchell Perez Roberts Turner Phillips Campbell Parker Evans Edwards Collins Stewart Morris Murphy Cook Bailey Cooper Richardson Cox Ward Brooks".split()),
"germanic": (
 "Lukas Felix Jonas Maximilian Leon Paul Elias Niklas Tobias Sebastian Florian Stefan Andreas Matthias Johannes Bastian Moritz Kilian Henrik Fabian Anna Lena Laura Sophie Marie Lea Hannah Johanna Clara Katharina Greta Lisa Mia Emilia Frieda Antonia Ingrid Heike Sabine Birgit Annika Vera Nina Carla Pia Elke Astrid Helena Ronja Theresa".split(),
 "Müller Schmidt Schneider Fischer Weber Meyer Wagner Becker Schulz Hoffmann Bauer Richter Klein Wolf Schröder Neumann Schwarz Zimmermann Braun Krüger Hofmann Lang Werner Krause Lehmann Köhler Huber Kaiser Fuchs Peters Lang Scholz Möller Weiß Jung Hahn Vogel Friedrich Keller Günther Frank Berger Winkler Roth Beck Lorenz Baumann Franke Albrecht".split()),
"dutch": (
 "Daan Sem Lucas Finn Milan Levi Bram Thijs Jesse Tim Sven Ruben Joris Niels Bas Pieter Willem Maarten Floris Koen Emma Julia Sophie Mila Tess Sara Eva Fenna Roos Lotte Anouk Femke Saskia Maaike Marieke Ingeborg Hanneke Lieke Noor Bregje Sanne Joke Wende Hilde Marloes Anke Janneke Geertje Mette Linde".split(),
 "Jansen Vermeulen Bakker Visser Smit Meijer Bos Mulder Groot Bemmel Vries Dijkstra Boer Brouwer Kok Hendriks Maas Verhoeven Koster Prins Huisman Peeters Kuijpers Willems Aarts Dekker Roos Scholten Postma Wijnen Timmermans Sanders Hermans Evers Vink Schipper Kuipers Veld Beek Hoek Linden Berg Heuvel Akker Graaf Wal Ven Horst Bruin Best".split()),
"french": (
 "Étienne Lucas Hugo Louis Jules Léo Gabriel Arthur Raphaël Nathan Antoine Théo Maxime Clément Romain Julien Florent Baptiste Quentin Damien Camille Chloé Manon Léa Emma Sarah Inès Jade Louise Alice Juliette Clara Lucie Margaux Élise Amélie Pauline Noémie Capucine Sandrine Adèle Coralie Maëlle Océane Solène Aurélie Delphine Margot Salomé Ninon".split(),
 "Martin Bernard Dubois Thomas Robert Petit Durand Leroy Moreau Simon Laurent Lefebvre Michel Garcia David Bertrand Roux Vincent Fournier Girard Bonnet Dupont Lambert Rousseau Mercier Blanc Guerin Boyer Garnier Chevalier Francois Legrand Gauthier Perrin Morin Henry Roussel Mathieu Clement Gaillard Caron Renaud Marchand Dumas Olivier Brun Lemoine Aubert Charpentier".split()),
"nordic": (
 "Erik Johan Lars Anders Karl Nils Gustav Henrik Magnus Oskar Emil Axel Viktor Mattias Fredrik Björn Sten Rasmus Mikkel Jakob Astrid Ingrid Linnea Saga Elin Maja Ebba Alva Wilma Signe Frida Sofia Hanna Klara Solveig Annika Greta Kerstin Maja Tuva Sigrid Liv Mette Hilde Kari Nora Aino Sanna Helga Birgitta".split(),
 "Andersson Johansson Karlsson Nilsson Eriksson Larsson Olsson Persson Svensson Gustafsson Pettersson Jonsson Jansson Hansson Bengtsson Lindberg Bergström Lindström Lindqvist Lundberg Berg Axelsson Holm Sandberg Ek Sjöberg Wallin Engström Nyström Bjørnstad Dahl Haugen Hauge Moen Lie Solberg Pedersen Kristiansen Nygaard Aas Virtanen Korhonen Mäkinen Nieminen Laine Heikkinen Koskinen Järvinen Lehtinen Saarinen".split()),
"south_asian": (
 "Aarav Arjun Vivaan Aditya Rohan Kabir Ishaan Ananya Aanya Diya Priya Anika Saanvi Ira Myra Riya Neha Pooja Kavya Sneha Meera Tara Nisha Divya Lakshmi Aditi Rahul Vikram Karthik Suresh Anil Deepak Sanjay Manish Nikhil Ravi Arun Gaurav Siddharth Aditya Naina Shreya Aishwarya Tanvi Ishita Mira Aryan Dev Rohit Varun".split(),
 "Sharma Verma Gupta Singh Kumar Patel Reddy Nair Iyer Rao Mehta Shah Joshi Desai Chauhan Bhatt Malhotra Kapoor Chopra Banerjee Mukherjee Das Bose Ghosh Pillai Menon Krishnan Subramanian Naidu Agarwal Saxena Mishra Pandey Tiwari Yadav Choudhary Sengupta Chatterjee Dutta Bhatia Khanna Sethi Anand Bajaj Kohli Rana Thakur Goyal Jain Sinha".split()),
"east_asian": (
 "Wei Jing Hao Lei Yan Min Feng Tao Hui Ying Xin Chen Ling Fang Jun Li Mei Na Ping Qing Wen Yi Zhen Cheng Kai Jia Wai Ming Keat Boon Hui Siti Mei-Ling Jia-Hao Soo-Jin Kenji Haruki Sora Yuki Ren Aiko Hana Mio Ryo Daiki Yuna Akira Sakura Noa Riku".split(),
 "Tan Lim Lee Wong Ng Chan Cheong Goh Koh Ong Teo Yeo Chong Low Sim Chua Chin Foo Heng Toh Wang Li Zhang Liu Chen Yang Huang Zhao Wu Zhou Xu Sun Ma Zhu Hu Guo Lin He Gao Luo Yamamoto Sato Suzuki Takahashi Tanaka Watanabe Ito Nakamura Kobayashi Kato".split()),
"african": (
 "Chinedu Emeka Obioma Ngozi Chidi Adaeze Ifeoma Tunde Yusuf Amara Kwame Kofi Ama Abena Yaw Femi Bola Sade Chiamaka Uche Wanjiru Kamau Njoroge Otieno Wambui Akinyi Mwangi Onyango Achieng Kibet Thabo Sipho Lerato Nomsa Bongani Zanele Naledi Kagiso Tariro Farai Tatenda Rudo Blessing Precious Gift Mercy Grace Daniel Samuel Esther Joy".split(),
 "Okafor Okeke Eze Nwosu Adeyemi Adebayo Okonkwo Balogun Afolabi Mensah Owusu Asante Boateng Acheampong Mwangi Kamau Otieno Ochieng Njoroge Wanjala Mutua Kimani Ndlovu Dlamini Nkosi Mabaso Khumalo Mahlangu Sithole Moyo Banda Phiri Tembo Chikwava Mutasa Abubakar Bello Ibrahim Suleiman Yakubu Diallo Traoré Koné Touré Cissé Bamba Keita Sow Ba Camara".split()),
"latin": (
 "Mateo Santiago Sebastián Diego Tomás Nicolás Joaquín Benjamín Lucas Martín Felipe Andrés Gabriel Emiliano Rodrigo Valentina Sofía Isabella Camila Lucía Mariana Daniela Gabriela Antonella Renata Catalina Florencia Paula Ximena Regina João Pedro Gustavo Rafael Thiago Bruno Caio Lara Beatriz Helena Manuela Larissa Ana Carolina Fernanda Juliana Mariana Vinícius Rodrigo Larissa".split(),
 "García Rodríguez Martínez López González Pérez Sánchez Ramírez Torres Flores Rivera Gómez Díaz Cruz Morales Reyes Gutiérrez Ortiz Chávez Ramos Vargas Castillo Jiménez Romero Navarro Soler Costa Herrera Aguilar Mendoza Silva Santos Oliveira Souza Lima Pereira Ferreira Almeida Costa Carvalho Gomes Ribeiro Rocha Dias Nascimento Andrade Barbosa Cardoso Teixeira Moreira".split()),
"middle_eastern": (
 "Omar Yusuf Karim Tariq Sami Rami Nadia Layla Yara Lina Amir Hadi Noor Dana Maya Tamar Yael Noa Itai Eitan Avishai Roni Shira Tal Ronen Amit Gilad Lior Adi Daniel Avigail Yonatan Hila Maya Ayelet Boaz Erez Hadas Inbal Naomi Ariel Ido Omer Shai Nitzan Yael Aviv Ofir Doron Keren".split(),
 "Haddad Khalil Nasser Salem Hassan Mansour Aziz Rahman Karam Saab Cohen Levi Mizrahi Peretz Biton Avraham Friedman Katz Shapira Azoulay Dahan Gabay Malka Ben-David Barak Segal Rosen Adler Klein Weiss Ben-Ami Sharabi Amar Tal Eldar Geva Harel Lavi Nahmias Ofek Raz Shani Tzur Yadin Zohar Almog Bar Doron Gal Nir".split()),
"slavic": (
 "Jakub Jan Tomáš Petr Martin Ondřej Filip Vojtěch Adam Lukáš Marek Piotr Paweł Krzysztof Michał Tomasz Mateusz Jakub Kacper Szymon Tereza Anna Eliška Adéla Karolína Kateřina Barbora Natálie Magdalena Zuzana Aleksandra Katarzyna Magdalena Zofia Julia Maja Lena Wiktoria Kinga Marta Agnieszka Ewa Kasia Olga Nadia Vera Milena Daria Ivana Petra".split(),
 "Novák Svoboda Novotný Dvořák Černý Procházka Kučera Veselý Horák Němec Pokorný Marek Pospíšil Hájek Nowak Kowalski Wiśniewski Wójcik Kowalczyk Kamiński Lewandowski Zieliński Szymański Woźniak Dąbrowski Kozłowski Mazur Jankowski Wojciechowski Kwiatkowski Krawczyk Kaczmarek Piotrowski Grabowski Pawłowski Michalski Nowicki Adamczyk Dudek Zając Wieczorek Wróbel Jabłoński Majewski Olszewski Stępień Malinowski Jaworski Sikora Walczak".split()),
"italian": (
 "Lorenzo Francesco Alessandro Leonardo Matteo Andrea Gabriele Riccardo Tommaso Edoardo Giulia Sofia Aurora Alice Ginevra Emma Giorgia Martina Chiara Sara Beatrice Anna Ludovica Vittoria Elena Federico Davide Simone Marco Luca Giuseppe Antonio Valentina Eleonora Francesca Camilla Bianca Greta Nicole Alessia Marta Ilaria Serena Roberta Cristina Paolo Stefano Giovanni Caterina Silvia".split(),
 "Rossi Russo Ferrari Esposito Bianchi Romano Colombo Ricci Marino Greco Bruno Gallo Conti Costa Giordano Mancini Rizzo Lombardi Moretti Barbieri Fontana Santoro Mariani Rinaldi Caruso Ferrara Galli Martini Leone Longo Gentile Martinelli Vitale Lombardo Serra Coppola Sanna Bianco Marchetti Parisi Villa Conte Ferraro Bellini Basile Riva Donati Piras Sala Monti".split()),
}

COUNTRY_REGION = {
 "United Kingdom":"anglo","Ireland":"anglo","United States":"american","Canada":"american",
 "Australia":"anglo","New Zealand":"anglo","South Africa":"anglo",
 "Germany":"germanic","Austria":"germanic","Switzerland":"germanic",
 "Netherlands":"dutch","Belgium":"dutch",
 "France":"french","Luxembourg":"french",
 "Sweden":"nordic","Denmark":"nordic","Norway":"nordic","Finland":"nordic","Iceland":"nordic","Estonia":"nordic",
 "India":"south_asian","Pakistan":"south_asian","Bangladesh":"south_asian","Sri Lanka":"south_asian",
 "Singapore":"east_asian","Hong Kong":"east_asian","Malaysia":"east_asian","China":"east_asian","Taiwan":"east_asian",
 "Japan":"east_asian","South Korea":"east_asian","Indonesia":"east_asian","Philippines":"east_asian","Vietnam":"east_asian","Thailand":"east_asian",
 "Nigeria":"african","Kenya":"african","Uganda":"african","Ghana":"african","Ethiopia":"african","Tanzania":"african","Zimbabwe":"african","Rwanda":"african",
 "Spain":"latin","Portugal":"latin","Brazil":"latin","Chile":"latin","Argentina":"latin","Colombia":"latin","Mexico":"latin","Peru":"latin","Uruguay":"latin","Ecuador":"latin",
 "Israel":"middle_eastern","United Arab Emirates":"middle_eastern","Turkey":"middle_eastern","Lebanon":"middle_eastern","Egypt":"middle_eastern","Saudi Arabia":"middle_eastern",
 "Poland":"slavic","Czech Republic":"slavic","Czechia":"slavic","Slovakia":"slavic","Croatia":"slavic","Serbia":"slavic","Ukraine":"slavic","Russia":"slavic","Bulgaria":"slavic","Romania":"slavic","Slovenia":"slavic",
 "Italy":"italian",
}
DEFAULT_MIX = ["anglo","american","germanic","french","south_asian","latin","nordic","east_asian","african","dutch"]


def region_for(country, i):
    c = (country or "").strip()
    if c in COUNTRY_REGION:
        return COUNTRY_REGION[c]
    return DEFAULT_MIX[i % len(DEFAULT_MIX)]


HONOR = re.compile(r"^(Dr\.?|Prof\.?|Mr\.?|Ms\.?|Mrs\.?|Sir|Dame)\s+", re.I)


def word_sub(text, old, new):
    if not old or not isinstance(text, str):
        return text
    return re.sub(r"\b" + re.escape(old) + r"\b", new, text)


def main():
    orig = {r["id"]: r for r in json.load(open(SRC))}
    rows = json.load(open(DATA))
    used = set()
    # avoid generating any name equal to a REAL attendee full name
    real_names = {(orig[r["id"]].get("full_name") or "").strip().lower() for r in rows}

    for i, r in enumerate(rows):
        reg = region_for(r.get("country"), i)
        firsts, lasts = POOLS[reg]
        o = orig[r["id"]]
        real_tokens = {t.lower() for t in re.findall(r"[A-Za-z]{3,}", o.get("full_name") or "")}

        # pick a unique new name, avoiding real-name collisions
        new = None
        for _ in range(400):
            f = random.choice(firsts); l = random.choice(lasts)
            full = f"{f} {l}"
            if full.lower() in used or full.lower() in real_names:
                continue
            if f.lower() in real_tokens or l.lower() in real_tokens:
                continue
            new = (full, f, l); break
        if not new:  # extreme fallback
            f = random.choice(firsts); l = random.choice(lasts)
            new = (f"{f} {l} {i}", f, l)
        new_full, new_first, new_last = new
        used.add(new_full.lower())

        # old fake name (as model produced it) -> rewrite references
        old_full_raw = (r.get("full_name") or "").strip()
        old_core = HONOR.sub("", old_full_raw).strip()
        toks = old_core.split()
        old_first = toks[0] if toks else ""
        old_last = toks[-1] if len(toks) > 1 else ""

        fields = ["biography", "research_summary", "how_i_can_help_others", "how_others_can_help_me", "job_title", "company"]
        for fld in fields:
            v = r.get(fld)
            if isinstance(v, str):
                v = v.replace(old_full_raw, new_full).replace(old_core, new_full)
                v = word_sub(v, old_last, new_last)
                v = word_sub(v, old_first, new_first)
                r[fld] = v
        # excerpts dict
        exc = r.get("excerpts") or {}
        for k, v in list(exc.items()):
            if isinstance(v, str):
                v = v.replace(old_full_raw, new_full).replace(old_core, new_full)
                v = word_sub(v, old_last, new_last)
                v = word_sub(v, old_first, new_first)
                exc[k] = v
        r["full_name"] = new_full

    json.dump(rows, open(DATA, "w"), ensure_ascii=False, indent=1)
    from collections import Counter
    names = Counter(r["full_name"] for r in rows)
    dups = {n: c for n, c in names.items() if c > 1}
    print(f"rows: {len(rows)}  distinct names: {len(names)}  remaining dups: {len(dups)} {dups}")


if __name__ == "__main__":
    main()
