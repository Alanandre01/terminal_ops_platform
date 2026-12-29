{#
  Fenêtre des copies exactes d'un objet JSON : même fichier et même contenu. La position dans le fichier ne compte
  pas, un doublon peut être loin de l'original. La même ligne dans le fichier d'une autre journée n'est pas une
  copie : un mouvement planifié revient tous les jours.
  COUNT(*) sur cette fenêtre donne le nombre de copies reçues, ROW_NUMBER() désigne la première.
#}
{% macro exact_copies_window() -%}
    PARTITION BY source_file, TO_JSON(record)
{%- endmacro %}
