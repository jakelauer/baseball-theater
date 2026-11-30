"""The studied players. mode "yoy": shift from season-1 to season; mode "cp": in-season changepoint in `season`.
grp: G = gain, D = decline (contrast)."""
PLAYERS = [
	# hitters, gains
	("George Springer", "bat", "yoy", 2025, "G"), ("Cal Raleigh", "bat", "yoy", 2025, "G"), ("Bobby Witt", "bat", "yoy", 2024, "G"), ("Jurickson Profar", "bat", "yoy", 2024, "G"),
	("Marcell Ozuna", "bat", "yoy", 2023, "G"), ("Cody Bellinger", "bat", "yoy", 2023, "G"), ("Brice Turang", "bat", "yoy", 2025, "G"), ("Jeremy Pena", "bat", "yoy", 2025, "G"),
	("Elly De La Cruz", "bat", "yoy", 2024, "G"), ("Vladimir Guerrero", "bat", "yoy", 2024, "G"), ("Aaron Judge", "bat", "yoy", 2022, "G"), ("Spencer Torkelson", "bat", "yoy", 2025, "G"),
	("Corbin Carroll", "bat", "cp", 2024, "G"), ("Trea Turner", "bat", "cp", 2023, "G"), ("Kyle Stowers", "bat", "yoy", 2025, "G"), ("Michael Harris", "bat", "cp", 2025, "G"),
	("J.D. Martinez", "bat", "yoy", 2014, "G"), ("Jose Bautista", "bat", "yoy", 2010, "G"), ("Daniel Murphy", "bat", "yoy", 2016, "G"), ("Justin Turner", "bat", "yoy", 2014, "G"),
	# pitchers, gains
	("Trevor Rogers", "pit", "yoy", 2025, "G"), ("Hunter Greene", "pit", "yoy", 2024, "G"), ("Jack Flaherty", "pit", "yoy", 2024, "G"), ("Yusei Kikuchi", "pit", "yoy", 2023, "G"),
	("Blake Snell", "pit", "cp", 2023, "G"), ("Hunter Brown", "pit", "cp", 2024, "G"), ("Chris Sale", "pit", "yoy", 2024, "G"), ("Tarik Skubal", "pit", "yoy", 2023, "G"),
	("Nathan Eovaldi", "pit", "yoy", 2025, "G"), ("Carlos Rodon", "pit", "yoy", 2025, "G"), ("Nick Pivetta", "pit", "yoy", 2025, "G"), ("Luke Weaver", "pit", "yoy", 2024, "G"),
	("Louie Varland", "pit", "yoy", 2025, "G"), ("Tanner Scott", "pit", "yoy", 2023, "G"), ("Aroldis Chapman", "pit", "yoy", 2025, "G"), ("Cristopher Sanchez", "pit", "yoy", 2025, "G"),
	("Jake Arrieta", "pit", "yoy", 2014, "G"), ("Lucas Giolito", "pit", "yoy", 2019, "G"), ("Gerrit Cole", "pit", "yoy", 2018, "G"), ("Robbie Ray", "pit", "yoy", 2021, "G"),
	# declines
	("Carlos Correa", "bat", "yoy", 2023, "D"), ("Jose Abreu", "bat", "yoy", 2023, "D"), ("Matt Olson", "bat", "yoy", 2024, "D"), ("Jordan Montgomery", "pit", "yoy", 2024, "D"),
	("Brandon Drury", "bat", "yoy", 2024, "D"), ("Tim Anderson", "bat", "yoy", 2023, "D"), ("Adam Wainwright", "pit", "yoy", 2023, "D"), ("Seth Lugo", "pit", "yoy", 2025, "D"),
	("Erick Fedde", "pit", "yoy", 2025, "D"), ("Steven Kwan", "bat", "cp", 2024, "D"),
]
