from rag_qa import driver, BASE_DIR
import pandas as pd

def init_neo4j_graph():
    print("[1/2] 正在读取 CSV 并构建 Neo4j 知识图谱...")

    # 读取所有 CSV
    colleges = pd.read_csv(BASE_DIR / "colleges.csv", dtype=str)
    courses = pd.read_csv(BASE_DIR / "courses.csv", dtype=str)
    indicators = pd.read_csv(BASE_DIR / "indicators.csv", dtype=str)
    offers = pd.read_csv(BASE_DIR / "offers.csv", dtype=str)
    supports = pd.read_csv(BASE_DIR / "supports.csv", dtype=str)
    prerequisites = pd.read_csv(BASE_DIR / "prerequisites.csv", dtype=str)

    with driver.session() as session:
        # 按唯一键合并节点，保留已有数据。

        # 创建约束
        session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (c:College) REQUIRE c.id IS UNIQUE")
        session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (c:Course) REQUIRE c.code IS UNIQUE")
        session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (i:Indicator) REQUIRE i.id IS UNIQUE")

        # 批量导入节点 (使用 UNWIND 提升速度)
        session.run("UNWIND $data AS row MERGE (c:College {id: row.collegeId}) SET c.name = row.collegeName",
                    data=colleges.to_dict('records'))
        session.run("UNWIND $data AS row MERGE (c:Course {code: row.code}) SET c.name = row.name, c.module = row.module, c.courseType = row.courseType, c.credits = row.credits",
                    data=courses.to_dict('records'))
        session.run("UNWIND $data AS row MERGE (i:Indicator {id: row.indicatorId}) SET i.name = row.name, i.level = row.level",
                    data=indicators.to_dict('records'))
        hierarchy = [{'child': row['indicatorId'], 'parent': row['indicatorId'].split('.')[0]}
                     for row in indicators.to_dict('records') if '.' in row['indicatorId']]
        if hierarchy:
            session.run("""
                UNWIND $data AS row
                MATCH (child:Indicator {id: row.child}), (parent:Indicator {id: row.parent})
                MERGE (child)-[:PART_OF]->(parent)
            """, data=hierarchy)

        # 导入关系
        session.run("""
            UNWIND $data AS row 
            MATCH (col:College {id: row.collegeId}), (c:Course {code: row.course_code}) 
            MERGE (col)-[:OFFERS]->(c)
        """, data=offers.to_dict('records'))

        # 将 H/M/L 转换为 高/中/低 后导入
        supports['level'] = supports['level'].map({"H": "高", "M": "中", "L": "低"}).fillna("未知")
        session.run("""
            UNWIND $data AS row 
            MATCH (c:Course {code: row.course_code}), (i:Indicator {id: row.indicator_id}) 
            MERGE (c)-[r:SUPPORTS]->(i) SET r.strength = row.level
        """, data=supports.to_dict('records'))

        session.run("""
            UNWIND $data AS row 
            MATCH (c1:Course {code: row.from_course_code}), (c2:Course {code: row.to_course_code}) 
            MERGE (c1)-[:PREREQUISITE_OF]->(c2)
        """, data=prerequisites.to_dict('records'))

    print("Neo4j 图谱构建完成！")


