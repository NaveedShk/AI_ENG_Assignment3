# Part A - improvement: section chunks + metadata vs whole files

```
Per-question results
--------------------------------------------------------------------------------------------------------------
Q: What time do you close on Friday?
   expected : hours_access.txt / WHEN WE ARE OPEN
   baseline : [ok ] hours_access.txt (0.199)
   sections : [ok ] hours_access.txt / WHEN WE ARE OPEN (0.163)   (in top-3: True)
Q: Can I bring my dog?
   expected : faq.txt / ANIMALS
   baseline : [ok ] faq.txt (0.217)
   sections : [ok ] faq.txt / ANIMALS (0.171)   (in top-3: True)
Q: Is there wifi?
   expected : faq.txt / IS THERE WIRELESS INTERNET?
   baseline : [ok ] faq.txt (0.207)
   sections : [ok ] faq.txt / IS THERE WIRELESS INTERNET? (0.153)   (in top-3: True)
Q: Can I pay by card?
   expected : faq.txt / PAYMENT
   baseline : [ok ] faq.txt (0.200)
   sections : [ok ] faq.txt / PAYMENT (0.147)   (in top-3: True)
Q: Do you take bookings for a big group?
   expected : faq.txt / DO YOU TAKE RESERVATIONS?
   baseline : [ok ] faq.txt (0.210)
   sections : [ok ] faq.txt / DO YOU TAKE RESERVATIONS? (0.158)   (in top-3: True)
Q: Is there a car park nearby?
   expected : hours_access.txt / PARKING AND BICYCLES
   baseline : [ok ] hours_access.txt (0.209)
   sections : [ok ] hours_access.txt / PARKING AND BICYCLES (0.182)   (in top-3: True)
Q: How do I get there from the station?
   expected : hours_access.txt / GETTING HERE
   baseline : [ok ] hours_access.txt (0.201)
   sections : [ok ] hours_access.txt / GETTING HERE (0.155)   (in top-3: True)
Q: Do you have oat milk?
   expected : allergens.txt / WITHOUT MILK
   baseline : [ok ] allergens.txt (0.194)
   sections : [ok ] allergens.txt / WITHOUT MILK (0.144)   (in top-3: True)
Q: I have a severe nut allergy, is the almond croissant safe?
   expected : allergens.txt / NUTS
   baseline : [ok ] allergens.txt (0.149)
   sections : [ok ] allergens.txt / NUTS (0.092)   (in top-3: True)
Q: Is there gluten free bread?
   expected : allergens.txt / WITHOUT WHEAT
   baseline : [ok ] allergens.txt (0.173)
   sections : [ok ] allergens.txt / WITHOUT WHEAT (0.114)   (in top-3: True)
Q: How much is a flat white?
   expected : menu_drinks.txt / ESPRESSO BAR
   baseline : [ok ] menu_drinks.txt (0.218)
   sections : [ok ] menu_drinks.txt / ESPRESSO BAR (0.190)   (in top-3: True)
Q: Which teas are caffeine free?
   expected : menu_drinks.txt / TEA AND OTHER THINGS
   baseline : [ok ] menu_drinks.txt (0.188)
   sections : [ok ] menu_drinks.txt / TEA AND OTHER THINGS (0.168)   (in top-3: True)
Q: What sandwiches do you sell?
   expected : menu_food.txt / SANDWICHES
   baseline : [ok ] menu_food.txt (0.179)
   sections : [ok ] menu_food.txt / SANDWICHES (0.156)   (in top-3: True)
Q: Are pastries cheaper late in the day?
   expected : menu_food.txt / PASTRY CASE
   baseline : [ok ] menu_food.txt (0.157)
   sections : [ok ] menu_food.txt / PASTRY CASE (0.145)   (in top-3: True)
Q: How long are staff breaks?
   expected : staff_handbook.txt / SHIFTS
   baseline : [ok ] staff_handbook.txt (0.200)
   sections : [ok ] staff_handbook.txt / SHIFTS (0.139)   (in top-3: True)
Q: Why is the cafe called The Wandering Kettle?
   expected : story.txt / THE NAME
   baseline : [ok ] story.txt (0.150)
   sections : [MISS] story.txt / THE OWNER (0.145)   (in top-3: True)

Summary
--------------------------------------------------------------------------------------------------------------
metric                               baseline (files, k=5)      sections (k=3)
file hit@1                                        16/16               16/16   
section hit@1                                          n/a            15/16   
section hit@3                                          n/a            16/16   
avg context chars sent to LLM                         7321                1055
avg share of context that is noise                     95%                 66%
```
