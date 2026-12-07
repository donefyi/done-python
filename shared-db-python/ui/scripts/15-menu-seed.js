/* =====================================================================
   MENU SEED — one-time demo data for Menu Builder / Product Central,
   so the menu shows up populated in both the admin Menu Builder and
   the staff-facing Menu/Product view without anyone building it by
   hand first. Only runs if no menu has been created yet — anything an
   admin has already built (or deleted) is left completely alone.
   ===================================================================== */
window.MenuSeed = (function(){
  function uid(prefix){ return prefix + '-' + Date.now().toString(36) + Math.random().toString(36).slice(2,6); }
  function item(name, description, priceRows, allergens, itemType, extra){
    extra = extra || {};
    const hasFullRecipe = !!(extra.ingredients && extra.ingredients.length);
    return {
      id: uid('item'), name, description, image:'', video:'', isIngredient:false,
      servings: extra.servings||'', timeToCustomer: extra.timeToCustomer||'',
      tableware: extra.tableware||'', serveWith: extra.serveWith||'', allergens: allergens||[],
      prices: priceRows, itemType: itemType||'recipe',
      hasRecipe: hasFullRecipe, makerRequired: !!extra.makerRequired, overview: '', unitSystem:'metric',
      ingredients: extra.ingredients||[], steps: extra.steps||[],
      comment: extra.comment||'', questions:[], archived:false
    };
  }
  function p(size, price){ return { size, price }; }
  function ing(name, metric, imperial){ return { name, metric, imperial }; }
  function step(content){ return { type:'text', content }; }

  async function seedIfEmpty(){
    const existing = await Store.get('menu_products');
    if(existing && existing.length) return; // admin already has real menus — never touch it

    const product = { id: uid('prod'), title: 'The Maine Street Eatery Menu' };

    const sectionDefs = [
      { name:'Starters', items:[
        item('Buffalo Cauliflower Bites','Crispy roasted cauliflower tossed in house buffalo sauce, blue cheese dip.',[p('Regular','9.50')],['Milk'],'recipe',{
          servings:'1 as a starter', timeToCustomer:'8 min', tableware:'Small oval plate, side ramekin for dip',
          comment:'Sauce is medium heat — ask before adding extra hot sauce on the side.',
          ingredients:[ing('Cauliflower florets','300g','10.5oz'), ing('House buffalo sauce','60ml','2fl oz'), ing('Blue cheese dip','40g','1.5oz'), ing('Celery sticks','2','2')],
          steps:[step('Toss florets in batter and roast until golden.'), step('Toss hot florets in buffalo sauce.'), step('Plate with blue cheese dip and celery on the side.')],
        }),
        item('Crispy Calamari','Lightly fried calamari, lemon aioli, chili flakes.',[p('Regular','12.00')],['Molluscs','Cereals containing gluten','Eggs'],'recipe',{
          servings:'1 as a starter', timeToCustomer:'7 min', tableware:'Small oval plate, lemon wedge',
          comment:'Contains shellfish — always confirm with guest before serving.',
        }),
        item('Loaded Nachos','Corn tortilla chips, melted cheddar, jalapeños, salsa, sour cream, guacamole.',[p('Regular','11.00'),p('Sharing','16.00')],['Milk'],'recipe',{
          servings:'1–2 sharing', timeToCustomer:'10 min', tableware:'Large sharing platter', serveWith:'Extra salsa on request',
          comment:'Popular table-sharing order — confirm which size before firing.',
        }),
        item('Spinach & Artichoke Dip','Warm creamy dip with toasted flatbread.',[p('Regular','10.50')],['Milk','Cereals containing gluten'],'recipe',{
          servings:'1–2 sharing', timeToCustomer:'9 min', tableware:'Cast-iron dish, flatbread basket',
        }),
        item('Southern Fried Pickles','Crunchy battered pickle spears, chipotle ranch.',[p('Regular','8.50')],['Cereals containing gluten','Milk'],'recipe',{
          servings:'1 as a starter', timeToCustomer:'6 min', tableware:'Small basket, ramekin for sauce',
        }),
      ]},
      { name:'Soups & Salads', items:[
        item('Maine Clam Chowder','Classic New England chowder, bacon, potato, cream.',[p('Cup','7.00'),p('Bowl','9.50')],['Molluscs','Milk'],'recipe',{
          servings:'1', timeToCustomer:'5 min (batch-cooked)', tableware:'Chowder bowl, oyster crackers on the side',
          comment:'House signature — mention it when a guest asks for a recommendation.',
          ingredients:[ing('Clams','250g','9oz'), ing('Potato, diced','200g','7oz'), ing('Bacon lardons','60g','2oz'), ing('Heavy cream','200ml','7fl oz'), ing('Onion, diced','80g','3oz')],
          steps:[step('Render bacon, sweat onion.'), step('Add potato and clam stock, simmer until tender.'), step('Stir in cream and clams, warm through — do not boil.'), step('Finish with cracked pepper and a few oyster crackers.')],
        }),
        item('Tomato Basil Soup','Slow-simmered vine tomatoes, fresh basil, a swirl of cream.',[p('Cup','6.50'),p('Bowl','8.50')],['Milk'],'recipe',{
          servings:'1', timeToCustomer:'5 min (batch-cooked)', tableware:'Soup bowl', serveWith:'Grilled cheese add-on available',
        }),
        item('Caesar Salad','Romaine, parmesan, garlic croutons, classic Caesar dressing.',[p('Regular','10.00'),p('With Chicken','14.00')],['Milk','Eggs','Fish','Cereals containing gluten'],'recipe',{
          servings:'1', timeToCustomer:'6 min', tableware:'Large salad bowl',
          comment:'Dressing contains anchovy — always flag for guests avoiding fish.',
        }),
        item('Harvest Grain Bowl','Quinoa, roasted squash, kale, cranberries, feta, citrus vinaigrette.',[p('Regular','13.50')],['Milk'],'recipe',{
          servings:'1', timeToCustomer:'7 min', tableware:'Wide shallow bowl',
          comment:'Good vegetarian recommendation — naturally gluten-free too.',
        }),
        item('Classic Wedge Salad','Iceberg wedge, bacon, cherry tomato, blue cheese dressing.',[p('Regular','11.00')],['Milk'],'recipe',{
          servings:'1', timeToCustomer:'6 min', tableware:'Chilled plate',
        }),
      ]},
      { name:'Mains', items:[
        item('Maine Lobster Roll','Fresh lobster meat, light mayo dressing, toasted brioche roll, side of fries.',[p('Regular','24.00')],['Crustaceans','Cereals containing gluten','Eggs'],'recipe',{
          servings:'1', timeToCustomer:'10 min', tableware:'Wooden serving boat, fries ramekin', serveWith:'Hand-cut fries and a lemon wedge',
          makerRequired:true, comment:'Flagship dish — always mention shellfish allergy risk before serving.',
          ingredients:[ing('Lobster meat, picked','150g','5.5oz'), ing('Light mayo dressing','30g','1oz'), ing('Brioche roll, split-top','1','1'), ing('Butter, for toasting roll','15g','0.5oz'), ing('Chives, chopped','1 tsp','1 tsp')],
          steps:[step('Toast buttered brioche roll on the flat-top until golden.'), step('Fold lobster meat gently with dressing — do not overmix.'), step('Fill roll, garnish with chives, plate with fries.')],
        }),
        item('Grilled Salmon','Atlantic salmon, lemon butter, seasonal vegetables.',[p('Regular','22.00')],['Fish','Milk'],'recipe',{
          servings:'1', timeToCustomer:'14 min', tableware:'Large entrée plate',
        }),
        item('Chicken Parmesan','Breaded chicken breast, marinara, mozzarella, spaghetti.',[p('Regular','19.50')],['Cereals containing gluten','Milk','Eggs'],'recipe',{
          servings:'1', timeToCustomer:'16 min', tableware:'Large entrée plate, parmesan on the side',
        }),
        item('Fish & Chips','Beer-battered haddock, hand-cut fries, mushy peas, tartar sauce.',[p('Regular','18.00')],['Fish','Cereals containing gluten','Eggs'],'recipe',{
          servings:'1', timeToCustomer:'12 min', tableware:'Large entrée plate, lemon wedge',
        }),
        item('Vegetable Stir-Fry','Seasonal vegetables, jasmine rice, house soy-ginger sauce.',[p('Regular','15.50')],['Soybeans'],'recipe',{
          servings:'1', timeToCustomer:'10 min', tableware:'Large bowl',
          comment:'Our default vegan main — confirm no egg noodle swap requested.',
        }),
        item('Steak Frites','Grilled sirloin, herb butter, hand-cut fries.',[p('Regular','26.00')],['Milk'],'recipe',{
          servings:'1', timeToCustomer:'15 min', tableware:'Wooden board, fries ramekin',
          comment:'Always ask preferred doneness before firing to the grill.',
        }),
      ]},
      { name:'Burgers & Sandwiches', items:[
        item('Classic Cheeseburger','Beef patty, cheddar, lettuce, tomato, house sauce, brioche bun.',[p('Regular','15.00')],['Cereals containing gluten','Milk','Eggs'],'recipe',{
          servings:'1', timeToCustomer:'11 min', tableware:'Wooden board, fries ramekin', serveWith:'Hand-cut fries',
          comment:'Ask preferred doneness — default is medium.',
          ingredients:[ing('Beef patty, 180g','180g','6.3oz'), ing('Cheddar cheese slice','1','1'), ing('Brioche bun','1','1'), ing('Lettuce & tomato','—','—'), ing('House sauce','15g','0.5oz')],
          steps:[step('Grill patty to guest\'s preferred doneness, melt cheese in final minute.'), step('Toast bun, spread house sauce.'), step('Build burger and serve with fries.')],
        }),
        item('BBQ Pulled Pork Sandwich','Slow-cooked pulled pork, house BBQ sauce, coleslaw, brioche bun.',[p('Regular','14.50')],['Cereals containing gluten'],'recipe',{
          servings:'1', timeToCustomer:'8 min (pork pre-cooked)', tableware:'Wooden board',
        }),
        item('Club Sandwich','Triple-decker turkey, bacon, lettuce, tomato, mayo.',[p('Regular','13.50')],['Cereals containing gluten','Eggs'],'recipe',{
          servings:'1', timeToCustomer:'9 min', tableware:'Sandwich plate with frilled toothpicks',
        }),
        item('Veggie Burger','House-made plant patty, avocado, lettuce, tomato, vegan aioli.',[p('Regular','14.00')],['Cereals containing gluten','Soybeans'],'recipe',{
          servings:'1', timeToCustomer:'10 min', tableware:'Wooden board, fries ramekin',
          comment:'Patty and aioli are both vegan — good option to suggest for plant-based guests.',
        }),
      ]},
      { name:'Sides', items:[
        item('French Fries','Hand-cut, sea salt.',[p('Regular','5.50')],[],'recipe',{ servings:'1 side', timeToCustomer:'6 min', tableware:'Small ramekin' }),
        item('Sweet Potato Fries','Crispy sweet potato fries, chipotle mayo.',[p('Regular','6.50')],['Eggs'],'recipe',{ servings:'1 side', timeToCustomer:'7 min', tableware:'Small ramekin' }),
        item('Mac & Cheese','Creamy three-cheese sauce, toasted breadcrumb topping.',[p('Regular','7.50')],['Milk','Cereals containing gluten'],'recipe',{
          servings:'1 side', timeToCustomer:'8 min', tableware:'Small cast-iron dish',
          ingredients:[ing('Elbow macaroni','120g','4oz'), ing('Three-cheese sauce','150ml','5fl oz'), ing('Breadcrumb topping','20g','0.7oz')],
          steps:[step('Boil macaroni until al dente.'), step('Fold through hot cheese sauce.'), step('Top with breadcrumbs, gratin under salamander until golden.')],
        }),
        item('Coleslaw','Classic creamy coleslaw.',[p('Regular','4.50')],['Eggs'],'recipe',{ servings:'1 side', timeToCustomer:'3 min (pre-made)', tableware:'Small ramekin' }),
        item('Onion Rings','Beer-battered, house dipping sauce.',[p('Regular','6.50')],['Cereals containing gluten'],'recipe',{ servings:'1 side', timeToCustomer:'7 min', tableware:'Small basket' }),
      ]},
      { name:'Desserts', items:[
        item('New York Cheesecake','Classic baked cheesecake, berry compote.',[p('Slice','8.50')],['Milk','Eggs','Cereals containing gluten'],'recipe',{ servings:'1 slice', timeToCustomer:'4 min (pre-made)', tableware:'Dessert plate' }),
        item('Chocolate Lava Cake','Warm chocolate cake, molten center, vanilla ice cream.',[p('Regular','9.00')],['Milk','Eggs','Cereals containing gluten'],'recipe',{
          servings:'1', timeToCustomer:'12 min — bakes to order', tableware:'Dessert plate', serveWith:'Scoop of vanilla ice cream',
          comment:'Needs a 12-minute bake — fire this one early if the table wants dessert with coffee.',
          ingredients:[ing('Chocolate lava batter (pre-portioned)','1 ramekin','1 ramekin'), ing('Vanilla ice cream','1 scoop','1 scoop')],
          steps:[step('Bake ramekin at 200°C / 400°F for 12 minutes exactly.'), step('Rest 1 minute, then invert onto plate.'), step('Add ice cream scoop and serve immediately while the center is molten.')],
        }),
        item('Apple Pie à la Mode','Warm apple pie, vanilla ice cream, caramel drizzle.',[p('Slice','8.00')],['Cereals containing gluten','Milk'],'recipe',{ servings:'1 slice', timeToCustomer:'6 min', tableware:'Dessert plate' }),
        item('Key Lime Pie','Tart and creamy, graham crust, whipped cream.',[p('Slice','7.50')],['Milk','Eggs','Cereals containing gluten'],'recipe',{ servings:'1 slice', timeToCustomer:'4 min (pre-made)', tableware:'Dessert plate' }),
        item('Seasonal Berry Crumble','Warm mixed berries, oat crumble, vanilla ice cream.',[p('Regular','8.50')],['Cereals containing gluten','Milk'],'recipe',{ servings:'1', timeToCustomer:'9 min', tableware:'Small cast-iron dish' }),
      ]},
      { name:'Beverages', items:[
        item('Fresh Lemonade','Squeezed daily, lightly sweetened.',[p('Regular','4.50')],[],'retail',{ servings:'1 glass', timeToCustomer:'2 min', tableware:'Tall glass, straw' }),
        item('Iced Tea','House-brewed, choice of sweetened or unsweetened.',[p('Regular','3.50')],[],'retail',{
          servings:'1 glass', timeToCustomer:'2 min', tableware:'Tall glass, straw', comment:'Always ask sweetened or unsweetened before pouring.',
        }),
        item('Sparkling Water','Chilled, served with lime.',[p('Regular','3.00')],[],'retail',{ servings:'1 glass', timeToCustomer:'1 min', tableware:'Rocks glass, lime wedge' }),
        item('House Coffee','Freshly brewed, regular or decaf.',[p('Regular','3.50')],[],'retail',{ servings:'1 cup', timeToCustomer:'2 min', tableware:'Coffee cup, cream and sugar on the side' }),
        item('Craft Root Beer Float','House root beer, vanilla ice cream.',[p('Regular','6.00')],['Milk'],'retail',{ servings:'1 glass', timeToCustomer:'3 min', tableware:'Tall glass, long spoon and straw' }),
        item('Signature Mocktail','Fresh muddled berries, mint, soda, lime.',[p('Regular','7.00')],[],'retail',{ servings:'1 glass', timeToCustomer:'4 min', tableware:'Highball glass, mint garnish' }),
      ]},
    ];

    const sections = [];
    const allItems = [];
    sectionDefs.forEach(def=>{
      const sectionItems = def.items;
      const itemIds = sectionItems.map(it=>it.id);
      sections.push({ id: uid('sect'), productId: product.id, name: def.name, itemIds });
      allItems.push(...sectionItems);
    });

    await Store.set('menu_products', [product]);
    await Store.set('menu_sections', sections);
    await Store.set('menu_items', allItems);
  }

  return { seedIfEmpty };
})();
MenuSeed.seedIfEmpty(); // fire-and-forget — no-op once a real menu exists

