-- migrate:up
-- The full cropping pattern of each FRG-2024 Chapter 8 row ("Boro - Fallow - T. Aman"). Several patterns print the
-- same rice dose; without the name the app showed them as identical, unexplained options.
alter table ch8_rice_patterns add column pattern text;

-- migrate:down
alter table ch8_rice_patterns drop column pattern;
