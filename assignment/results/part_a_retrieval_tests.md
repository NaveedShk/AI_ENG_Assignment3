# Part A - retrieval tests (baseline: one file = one vector, top_k=3)

```
Q1: What time do you close on Friday?
    expected source: hours_access.txt
    #1 hours_access.txt     distance=0.1989
    #2 staff_handbook.txt   distance=0.2083
    #3 menu_food.txt        distance=0.2131
    evidence in top file: [WHEN WE ARE OPEN] Monday: 8:00 to 18:00 Tuesday: 8:00 to 18:00 Wednesday: closed Thursday: 8:00 to 20:00 Friday: 8:00 to 22:00 Saturday: 9...
    verdict: RELEVANT
```

```
Q2: Can I bring my dog?
    expected source: faq.txt
    #1 faq.txt              distance=0.2167
    #2 allergens.txt        distance=0.2350
    #3 menu_drinks.txt      distance=0.2429
    evidence in top file: [ANIMALS] Dogs are welcome on the small terrace at the top of the stairs, but not inside the room itself. There is a water bowl by...
    verdict: RELEVANT
```

```
Q3: Do you have oat milk?
    expected source: allergens.txt
    #1 allergens.txt        distance=0.1942
    #2 menu_drinks.txt      distance=0.2142
    #3 menu_food.txt        distance=0.2151
    evidence in top file: [WITHOUT MILK] Oat milk and soy milk are both available at no extra charge, and every espresso drink can be made with either. The thick...
    verdict: RELEVANT
```

```
Q4: How much does a flat white cost?
    expected source: menu_drinks.txt
    #1 menu_drinks.txt      distance=0.2134
    #2 faq.txt              distance=0.2230
    #3 menu_food.txt        distance=0.2236
    evidence in top file: [ESPRESSO BAR] Espresso - $2.80 Americano - $3.20 Flat White - $4.00 Cafe Latte - $4.20 Mocha - $4.60 Every espresso drink is pulled fr...
    verdict: RELEVANT
```

```
Q5: Is there anything vegan I can eat?
    expected source: allergens.txt, menu_food.txt
    #1 allergens.txt        distance=0.1788
    #2 menu_food.txt        distance=0.1850
    #3 menu_drinks.txt      distance=0.2031
    evidence in top file: [WITHOUT ANIMAL PRODUCTS] Fully plant based at the moment: the roasted vegetable and hummus sandwich, the mushroom toast if we leave off the butte...
    verdict: RELEVANT
```

```
Q6: Who started the cafe and when?
    expected source: story.txt
    #1 story.txt            distance=0.2255
    #2 menu_drinks.txt      distance=0.2359
    #3 staff_handbook.txt   distance=0.2496
    evidence in top file: [THE OWNER] Mira Halloran opened the room above the bicycle shop in the spring of 2016. She had spent eleven years as a structural e...
    verdict: RELEVANT
```

```
Q7: What must staff do before the cafe opens?
    expected source: staff_handbook.txt
    #1 staff_handbook.txt   distance=0.1863
    #2 menu_drinks.txt      distance=0.2024
    #3 story.txt            distance=0.2351
    evidence in top file: [CLOSING] Last order is fifteen minutes before the posted closing time. After the final customer leaves: backflush the machine, em...
    verdict: RELEVANT
```

```
Q8: Where can I plug in my laptop?
    expected source: faq.txt
    #1 faq.txt              distance=0.2282
    #2 menu_drinks.txt      distance=0.2328
    #3 allergens.txt        distance=0.2378
    evidence in top file: [IS THERE WIRELESS INTERNET?] Yes. The network is called kettle-guest and the password is printed on the back of the paper coaster under your cup. It ...
    verdict: RELEVANT
```

```
Q9: 支払い方法は何がありますか？
    expected source: faq.txt
    #1 hours_access.txt     distance=0.2324
    #2 faq.txt              distance=0.2331
    #3 menu_food.txt        distance=0.2464
    evidence in top file: [PARKING AND BICYCLES] We have no car park. The coin lot behind the post office charges $2.00 per hour and is the closest option. Bicycles can ...
    verdict: PARTIAL
```

**Summary: 8 relevant, 1 partial, 0 not relevant out of 9**
