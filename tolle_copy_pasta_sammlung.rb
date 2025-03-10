# Turnier löschen:
# in backend:
bundle exec rails console
t = Tournament.find_by id: 1
t = Tournament.all.last


# alle tabellen sequenzen auf max +1 reseten; Falls es einfällt gerne ergänzen warum das gemacht wird
ActiveRecord::Base.connection.tables.each do |t|
  ActiveRecord::Base.connection.reset_pk_sequence!(t)
end


# ergebnis ändern
t = Team.where(name: "Lewwerworscht süß-sauer").first

sco = t.match_scores

sco.points =
sco.save!

# push db
make dumptruck
