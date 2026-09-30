CREATE INDEX skill_name IF NOT EXISTS FOR (n:Skill) ON (n.name);
CREATE INDEX career_name IF NOT EXISTS FOR (n:Career) ON (n.name);
