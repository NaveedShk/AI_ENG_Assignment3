# Part A - semantic search vs keyword matching

```
Question       : Is the cafe shut midweek?
Correct source : hours_access.txt (document says 'closed every Wednesday')
Query words    : ['cafe', 'midweek', 'shut']
  ...found in hours_access.txt: none
Keyword top-3  : ['menu_drinks.txt (1 words)', 'story.txt (1 words)', 'allergens.txt (0 words)']
Semantic top-3 : ['hours_access.txt (0.215)', 'menu_drinks.txt (0.217)', 'staff_handbook.txt (0.226)']
Keyword correct? NO   Semantic correct? yes
```

```
Question       : I'm vegan - is there anything I can eat?
Correct source : allergens.txt (document says 'fully plant based', never 'vegan')
Query words    : ['anything', 'eat', 'm', 'vegan']
  ...found in allergens.txt: none
Keyword top-3  : ['faq.txt (1 words)', 'staff_handbook.txt (1 words)', 'story.txt (1 words)']
Semantic top-3 : ['allergens.txt (0.177)', 'menu_food.txt (0.183)', 'menu_drinks.txt (0.201)']
Keyword correct? NO   Semantic correct? yes
```

```
Question       : I want something warm to drink because it is freezing outside
Correct source : menu_drinks.txt (document says 'steaming', 'temperature drops below ten degrees')
Query words    : ['drink', 'freezing', 'outside', 'want', 'warm']
  ...found in menu_drinks.txt: ['drink']
Keyword top-3  : ['allergens.txt (1 words)', 'faq.txt (1 words)', 'menu_drinks.txt (1 words)']
Semantic top-3 : ['menu_drinks.txt (0.165)', 'staff_handbook.txt (0.186)', 'story.txt (0.201)']
Keyword correct? NO   Semantic correct? yes
```
